// Non-destructive scene corrections (R-165..R-189).
// States: AWAITING_APPROVAL (paid) | READY (free, or paid + approved) -> RUNNING -> REVIEW (new DRAFT version)
//         -> DONE (version approved) | CANCELLED | BLOCKED | FAILED | NEEDS_RECONCILIATION
// Paid work of a correction runs through the Operation Gateway with idem key "corr:<id>", so the same
// correction can never be paid twice. Owner approval = one-time override of soft limits; hard caps stay.
import type { BudgetConfig } from "../config";
import { usage, type Unit } from "../budget";
import { opId } from "../gateway";
import { newToken } from "../approvals";
import type { RegenConfig } from "./config";
import { plan, type CorrectionKind, type Plan, KINDS } from "./planner";
import { assetAvailable, activeVersion, createVersion, getVersion, sceneCost, segmentsOf, tracksOf, type NewVersion } from "./versions";
import { getCharacter } from "./characters";

export interface CorrectionRequest {
  scene_id?: string;
  version_id?: string;                 // default: the active version of scene_id
  kind: CorrectionKind;
  character_id?: string | null;
  segment_idx?: number[];
  instruction?: string | null;
  params?: Record<string, unknown>;
  month: string;
  actor?: string;
}

const OPEN = ["AWAITING_APPROVAL", "READY", "RUNNING", "REVIEW", "NEEDS_RECONCILIATION"];

export async function remaining(db: D1Database, cfg: BudgetConfig, month: string) {
  const credits = await usage(db, "CREDIT", "month=?", [month]);
  const azn = await usage(db, "AZN", "month=?", [month]);
  const r = (x: number) => Math.round(x * 100) / 100;
  return { credits: r(cfg.credits_month - credits), azn_auto: r(cfg.month_auto - azn), azn_hard: r(cfg.month_hard - azn) };
}

export async function requestCorrection(db: D1Database, cfg: BudgetConfig, regen: RegenConfig, q: CorrectionRequest,
  trusted: { identity_authorized?: boolean } = {}) {
  if (!KINDS.includes(q.kind)) throw new Error("unknown correction kind");
  const base = q.version_id ? await getVersion(db, q.version_id) : q.scene_id ? await activeVersion(db, q.scene_id) : null;
  if (!base) throw new Error("unknown scene version");
  const params: Record<string, unknown> = { ...(q.params ?? {}) };
  // identity_authorized can only be granted by authorizeIdentity() (owner button), never by the request itself
  delete params.identity_authorized;
  if (trusted.identity_authorized) params.identity_authorized = true;
  const character = q.character_id ? await getCharacter(db, q.character_id) : null;
  if (q.character_id && !character) throw new Error("unknown character");

  // Same ask on the same version while one is still open: return it instead of creating a duplicate.
  const paramsJson = JSON.stringify(params);
  const dup = await db.prepare(`SELECT * FROM corrections WHERE base_version_id=? AND kind=? AND COALESCE(character_id,'')=? AND params_json=? AND COALESCE(instruction,'')=?
      AND state IN (${OPEN.map(() => "?").join(",")})`)
    .bind(base.id, q.kind, q.character_id ?? "", paramsJson, q.instruction ?? "", ...OPEN).first<any>();
  if (dup) return { correction: dup, plan: JSON.parse(dup.plan_json) as Plan, deduplicated: true };

  const segments = await segmentsOf(db, base.id);
  const tracks = (await tracksOf(db, base.id)).map((t: any) => t.track);
  const segment_idx = q.segment_idx?.length ? q.segment_idx
    : character ? segments.filter((s: any) => s.character_id === character.id).map((s: any) => s.idx) : [];
  const p = plan(regen, {
    kind: q.kind,
    character: character ? { id: character.id, scope: character.scope, voice_ref_status: character.voice_ref_status,
      voice_ref_available: await refsAvailable(db, character.voice_ref_asset_ids) } : null,
    segment_idx, segments, tracks,
    has_source_audio: await assetAvailable(db, base.audio_asset_id),
    has_video: await assetAvailable(db, base.video_asset_id),
    duration_ms: base.duration_ms ?? 0,
    params: params as any,
    scene_cost: await sceneCost(db, base.scene_id),
    remaining: await remaining(db, cfg, q.month),
  });

  const id = `corr_${newToken()}`;
  const chosen = p.chosen;
  const state = !chosen ? "BLOCKED" : chosen.paid ? "AWAITING_APPROVAL" : "READY";
  const unit: Unit | null = chosen?.unit ?? null;
  await db.batch([
    db.prepare(`INSERT INTO corrections (id, scene_id, base_version_id, kind, character_id, segment_idx_json, instruction, params_json, plan_json, method,
        price_status, requires_paid, est_azn, est_credits, state, block_reason, op_id, actor)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
      .bind(id, base.scene_id, base.id, q.kind, q.character_id ?? null, JSON.stringify(segment_idx), q.instruction ?? null, paramsJson, JSON.stringify(p),
        chosen?.method ?? "none", chosen?.price_status ?? "UNKNOWN", chosen?.paid ? 1 : 0,
        unit === "AZN" ? chosen?.est ?? 0 : 0, unit === "CREDIT" ? chosen?.est ?? 0 : 0, state, p.blocked_reason,
        chosen?.paid ? await opId(`corr:${id}`) : null, q.actor ?? "owner"),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, 'correction:request', ?)")
      .bind(q.actor ?? "owner", JSON.stringify({ id, kind: q.kind, base: base.id, method: chosen?.method ?? null, state })),
  ]);
  return { correction: await getCorrection(db, id), plan: p, deduplicated: false };
}

async function refsAvailable(db: D1Database, idsJson: string | null) {
  let ids: string[] = [];
  try { ids = JSON.parse(idsJson || "[]"); } catch { ids = []; }
  if (!ids.length) return false;
  for (const id of ids) if (!(await assetAvailable(db, id))) return false;
  return true;
}

export async function getCorrection(db: D1Database, id: string) {
  return db.prepare("SELECT * FROM corrections WHERE id=?").bind(id).first<any>();
}

/**
 * Owner approves a paid correction. Unknown price => the owner must give a ceiling (max_azn / max_credits).
 * Creates a one-time override for the correction's Gateway operation: soft limits are skipped once, the
 * monthly hard cap (AZN 300, credit month) still applies.
 */
export async function approveCorrection(db: D1Database, id: string, actor: string, ceiling: { max_azn?: number; max_credits?: number } = {}) {
  const c = await getCorrection(db, id);
  if (!c) throw new Error("unknown correction");
  if (c.state !== "AWAITING_APPROVAL") return { ok: false, reason: `state ${c.state}` };
  const p = JSON.parse(c.plan_json) as Plan;
  const unit: Unit = p.chosen?.unit ?? (ceiling.max_credits ? "CREDIT" : "AZN");
  let est_azn = c.est_azn, est_credits = c.est_credits;
  if (c.price_status === "UNKNOWN") {
    const cap = unit === "CREDIT" ? ceiling.max_credits : ceiling.max_azn;
    if (!(cap && cap > 0)) return { ok: false, reason: "ceiling_required" };
    if (unit === "CREDIT") est_credits = cap; else est_azn = cap;
  }
  await db.batch([
    db.prepare(`UPDATE corrections SET state='READY', approved_max_azn=?, approved_max_credits=?, est_azn=?, est_credits=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')
        WHERE id=? AND state='AWAITING_APPROVAL'`).bind(est_azn, est_credits, est_azn, est_credits, id),
    db.prepare("INSERT INTO approvals (token, kind, op_id, unit, scope_type, scope_id, amount, details_json, state) VALUES (?, 'correction', ?, ?, 'correction', ?, ?, ?, 'APPROVED')")
      .bind(newToken(), c.op_id, unit, id, unit === "CREDIT" ? est_credits : est_azn, JSON.stringify({ method: c.method })),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, 'correction:approve', ?)").bind(actor, JSON.stringify({ id, est_azn, est_credits })),
  ]);
  return { ok: true };
}

/** Explicit owner authorisation to replace a PERMANENT character's voice identity (R-174). Re-plans the correction. */
export async function authorizeIdentity(db: D1Database, cfg: BudgetConfig, regen: RegenConfig, id: string, actor: string, month: string) {
  const c = await getCorrection(db, id);
  if (!c || c.state !== "BLOCKED" || c.block_reason !== "permanent_identity_needs_authorization") return { ok: false, reason: "not_applicable" };
  await db.batch([
    db.prepare("UPDATE corrections SET state='CANCELLED', updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?").bind(id),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, 'character:identity_change_authorized', ?)").bind(actor, JSON.stringify({ correction: id, character: c.character_id })),
  ]);
  const r = await requestCorrection(db, cfg, regen, { version_id: c.base_version_id, kind: c.kind, character_id: c.character_id,
    segment_idx: JSON.parse(c.segment_idx_json), instruction: c.instruction, params: JSON.parse(c.params_json), month, actor }, { identity_authorized: true });
  return { ok: true, correction: r.correction, plan: r.plan };
}

export async function cancelCorrection(db: D1Database, id: string, actor: string) {
  const r = await db.prepare("UPDATE corrections SET state='CANCELLED', updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND state IN ('AWAITING_APPROVAL','READY','BLOCKED')").bind(id).run();
  if (r.meta.changes === 1) await db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, 'correction:cancel', ?)").bind(actor, JSON.stringify({ id })).run();
  return { ok: r.meta.changes === 1 };
}

const nowSec = () => Math.floor(Date.now() / 1000);

/** Runner claims a READY correction (one runner only). Returns everything it needs to execute. */
export async function claimCorrection(db: D1Database, id: string, lease_sec = 900) {
  const r = await db.prepare(`UPDATE corrections SET state='RUNNING', attempts=attempts+1, lease_until=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')
      WHERE id=? AND state='READY'`).bind(nowSec() + lease_sec, id).run();
  const c = await getCorrection(db, id);
  if (!c) throw new Error("unknown correction");
  if (r.meta.changes !== 1) return { action: c.state === "RUNNING" ? "wait" : "skip", state: c.state };
  const base = await getVersion(db, c.base_version_id);
  return {
    action: "run", correction: { ...c, plan: JSON.parse(c.plan_json), params: JSON.parse(c.params_json), segment_idx: JSON.parse(c.segment_idx_json) },
    base, segments: await segmentsOf(db, base.id), tracks: await tracksOf(db, base.id),
    idem_key: c.requires_paid ? `corr:${id}` : null,
  };
}

/** Result stored in R2 first, then registered here as a new DRAFT version (idempotent). */
export async function completeCorrection(db: D1Database, id: string, v: Omit<NewVersion, "scene_id" | "parent_id" | "correction_id">, actor = "runner") {
  const c = await getCorrection(db, id);
  if (!c) throw new Error("unknown correction");
  if (c.result_version_id) return { ok: true, version_id: c.result_version_id, existing: true };
  if (c.state !== "RUNNING") return { ok: false, reason: `state ${c.state}` };
  const version_id = await createVersion(db, { ...v, scene_id: c.scene_id, parent_id: c.base_version_id, correction_id: id }, actor);
  await db.prepare("UPDATE corrections SET state='REVIEW', result_version_id=?, lease_until=NULL, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=?").bind(version_id, id).run();
  return { ok: true, version_id, existing: false };
}

/** Failures never trigger another paid attempt automatically (R-179). */
export async function failCorrection(db: D1Database, id: string, error: string, blocked = false) {
  await db.prepare(`UPDATE corrections SET state=?, block_reason=?, lease_until=NULL, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND state='RUNNING'`)
    .bind(blocked ? "BLOCKED" : "FAILED", error.slice(0, 300), id).run();
}

/**
 * Interrupted corrections (runner died). No paid request left => READY again (local steps are idempotent).
 * Paid request in flight or uncertain => the Gateway decides: SUBMITTED/SUCCEEDED are resumed by polling the same
 * request (READY, begin() returns poll/cached), SUBMITTING/NEEDS_RECONCILIATION wait for a human.
 */
export async function recoverCorrections(db: D1Database) {
  const stuck = (await db.prepare("SELECT id, op_id FROM corrections WHERE state='RUNNING' AND lease_until < ?").bind(nowSec()).all<{ id: string; op_id: string | null }>()).results;
  const out = { ready: 0, reconcile: 0 };
  for (const c of stuck) {
    const op = c.op_id ? await db.prepare("SELECT state FROM operations WHERE op_id=?").bind(c.op_id).first<{ state: string }>() : null;
    const uncertain = op && ["SUBMITTING", "NEEDS_RECONCILIATION"].includes(op.state);
    await db.prepare("UPDATE corrections SET state=?, lease_until=NULL, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND state='RUNNING'")
      .bind(uncertain ? "NEEDS_RECONCILIATION" : "READY", c.id).run();
    if (uncertain) out.reconcile++; else out.ready++;
  }
  return out;
}
