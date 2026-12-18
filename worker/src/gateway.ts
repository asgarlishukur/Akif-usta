// Operation Gateway: idempotency, checkpoint, resume. Every paid or credit-consuming action passes here.
//
// States: PLANNED -> RUNNING -> SUBMITTING -> SUBMITTED -> SUCCEEDED -> APPROVED
//         PAUSED_BUDGET | PAUSED_CREDIT | FAILED | NEEDS_RECONCILIATION | STALE
// The runner must call submitting() BEFORE sending a paid request and submitted() as soon as it has the
// provider request id, so a crash can never cause a second payment for the same work.
import type { BudgetConfig } from "./config";
import { commit, markUncertain, release, reserve, type Unit, type Violation } from "./budget";
import { consumeOverride, createApproval, hasOpOverride } from "./approvals";

export interface BeginRequest {
  idem_key: string;
  kind: string;
  month: string;
  production_id?: string | null;
  step_id?: string | null;
  scene_id?: string | null;
  week_id?: string | null;
  provider?: string;
  model?: string;
  params?: unknown;
  est_azn?: number;
  est_credits?: number;
  lease_sec?: number;
}

export type BeginResult =
  | { action: "run"; op_id: string }
  | { action: "cached"; op_id: string; result_asset_id: string | null }
  | { action: "poll"; op_id: string; provider_request_id: string | null }
  | { action: "wait"; op_id: string }
  | { action: "needs_human"; op_id: string; state: string }
  | { action: "paused"; op_id: string; unit: Unit; approval_token: string; violations: Violation[] };

const nowSec = () => Math.floor(Date.now() / 1000);

export async function opId(idem_key: string): Promise<string> {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(idem_key));
  return "op_" + [...new Uint8Array(h)].slice(0, 12).map(b => b.toString(16).padStart(2, "0")).join("");
}

export async function begin(db: D1Database, cfg: BudgetConfig, q: BeginRequest): Promise<BeginResult> {
  const op_id = await opId(q.idem_key);
  const est_azn = q.est_azn ?? 0, est_credits = q.est_credits ?? 0;
  await db.prepare(`INSERT OR IGNORE INTO operations (op_id, idem_key, kind, production_id, step_id, scene_id, week_id, month, provider, model, params_json, est_azn, est_credits, state)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?, 'PLANNED')`)
    .bind(op_id, q.idem_key, q.kind, q.production_id ?? null, q.step_id ?? null, q.scene_id ?? null, q.week_id ?? null, q.month,
      q.provider ?? null, q.model ?? null, JSON.stringify(q.params ?? null), est_azn, est_credits).run();

  const op = await db.prepare("SELECT * FROM operations WHERE op_id=?").bind(op_id).first<any>();
  switch (op.state) {
    case "SUCCEEDED": case "APPROVED": return { action: "cached", op_id, result_asset_id: op.result_asset_id };
    case "SUBMITTED": return { action: "poll", op_id, provider_request_id: op.provider_request_id };
    case "NEEDS_RECONCILIATION": case "STALE": return { action: "needs_human", op_id, state: op.state };
    case "SUBMITTING": return op.lease_until >= nowSec() ? { action: "wait", op_id } : await toReconciliation(db, op_id);
    case "FAILED": if (!op.regen_allowed) return { action: "needs_human", op_id, state: op.state }; break;
  }

  // Claim (one runner only). Expired RUNNING lease = crashed before any paid request was sent: safe to re-claim.
  const t = nowSec();
  const claim = await db.prepare(`UPDATE operations SET state='RUNNING', lease_until=?, attempts=attempts+1, regen_allowed=0,
       updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')
     WHERE op_id=? AND (state IN ('PLANNED','PAUSED_BUDGET','PAUSED_CREDIT') OR (state='FAILED' AND regen_allowed=1) OR (state='RUNNING' AND lease_until < ?))`)
    .bind(t + (q.lease_sec ?? 900), op_id, t).run();
  if (claim.meta.changes !== 1) return { action: "wait", op_id };

  const base = { op_id, month: q.month, production_id: q.production_id, step_id: q.step_id, scene_id: q.scene_id, week_id: q.week_id };
  const units: [Unit, number][] = [["AZN", est_azn], ["CREDIT", est_credits]];
  const reserved: Unit[] = [];
  for (const [unit, amount] of units) {
    if (amount <= 0) continue;
    const ov = await hasOpOverride(db, op_id, unit);
    const r = await reserve(db, cfg, { ...base, unit, amount, override: !!ov });
    if (!r.ok) {
      for (const u of reserved) await release(db, op_id, u);
      const state = unit === "AZN" ? "PAUSED_BUDGET" : "PAUSED_CREDIT";
      await db.prepare("UPDATE operations SET state=?, lease_until=NULL WHERE op_id=?").bind(state, op_id).run();
      const token = await createApproval(db, op_id, unit, r.violations, { kind: q.kind, step_id: q.step_id, scene_id: q.scene_id, production_id: q.production_id });
      return { action: "paused", op_id, unit, approval_token: token, violations: r.violations };
    }
    if (ov) await consumeOverride(db, ov);
    reserved.push(unit);
  }
  return { action: "run", op_id };
}

async function toReconciliation(db: D1Database, op_id: string): Promise<BeginResult> {
  await db.batch([
    db.prepare("UPDATE operations SET state='NEEDS_RECONCILIATION', lease_until=NULL WHERE op_id=?").bind(op_id),
    db.prepare("UPDATE ledger SET state='UNCERTAIN' WHERE op_id=? AND state='RESERVED'").bind(op_id),
  ]);
  return { action: "needs_human", op_id, state: "NEEDS_RECONCILIATION" };
}

/** Must be called right before a paid request leaves the runner. */
export async function submitting(db: D1Database, op_id: string, lease_sec = 900) {
  const r = await db.prepare("UPDATE operations SET state='SUBMITTING', lease_until=? WHERE op_id=? AND state='RUNNING'").bind(nowSec() + lease_sec, op_id).run();
  return r.meta.changes === 1;
}

export async function submitted(db: D1Database, op_id: string, provider_request_id: string) {
  const r = await db.prepare("UPDATE operations SET state='SUBMITTED', provider_request_id=?, lease_until=NULL WHERE op_id=? AND state IN ('SUBMITTING','RUNNING')")
    .bind(provider_request_id, op_id).run();
  return r.meta.changes === 1;
}

/** Result is already stored in R2 (asset id) BEFORE this call. Ledger reservations become actual costs. */
export async function succeed(db: D1Database, op_id: string, result_asset_id: string | null, actual: { AZN?: number | null; CREDIT?: number | null } = {}, source = "provider") {
  const stmts = [
    db.prepare("UPDATE operations SET state='SUCCEEDED', result_asset_id=?, lease_until=NULL, error=NULL, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE op_id=? AND state IN ('RUNNING','SUBMITTING','SUBMITTED','NEEDS_RECONCILIATION')")
      .bind(result_asset_id, op_id),
  ];
  for (const unit of ["AZN", "CREDIT"] as Unit[]) {
    const a = actual[unit];
    stmts.push(db.prepare("UPDATE ledger SET state='COMMITTED', actual=COALESCE(?, reserved), source=?, settled_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE op_id=? AND unit=? AND state IN ('RESERVED','UNCERTAIN')")
      .bind(a ?? null, a == null ? "estimate" : source, op_id, unit));
  }
  const res = await db.batch(stmts);
  return res[0].meta.changes === 1;
}

/** charged: none = nothing was billed (release), full = billed although it failed, unknown = reconcile later. */
export async function fail(db: D1Database, op_id: string, error: string, charged: "none" | "full" | "unknown") {
  if (charged === "unknown") {
    await db.batch([
      db.prepare("UPDATE operations SET state='NEEDS_RECONCILIATION', error=?, lease_until=NULL WHERE op_id=?").bind(error, op_id),
      db.prepare("UPDATE ledger SET state='UNCERTAIN' WHERE op_id=? AND state='RESERVED'").bind(op_id),
    ]);
    return;
  }
  const ledger = charged === "none"
    ? db.prepare("UPDATE ledger SET state='RELEASED', settled_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE op_id=? AND state='RESERVED'").bind(op_id)
    : db.prepare("UPDATE ledger SET state='COMMITTED', actual=reserved, settled_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE op_id=? AND state IN ('RESERVED','UNCERTAIN')").bind(op_id);
  await db.batch([
    db.prepare("UPDATE operations SET state='FAILED', error=?, lease_until=NULL WHERE op_id=?").bind(error, op_id),
    ledger,
  ]);
}

/** User allows regenerating a failed or stale result (explicit permission, R-92). */
export async function allowRegen(db: D1Database, op_id: string, actor: string) {
  await db.batch([
    db.prepare("UPDATE operations SET regen_allowed=1, state=CASE WHEN state IN ('STALE','SUCCEEDED') THEN 'FAILED' ELSE state END WHERE op_id=?").bind(op_id),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, 'allow_regen', ?)").bind(actor, JSON.stringify({ op_id })),
  ]);
}

/** Run at every runner start: crashed work is either safely re-claimable or flagged for reconciliation. */
export async function recover(db: D1Database) {
  const t = nowSec();
  const stuck = await db.prepare("SELECT op_id, state FROM operations WHERE state IN ('RUNNING','SUBMITTING') AND lease_until < ?").bind(t).all<{ op_id: string; state: string }>();
  let reclaimed = 0, reconcile = 0;
  for (const o of stuck.results) {
    if (o.state === "SUBMITTING") { await toReconciliation(db, o.op_id); reconcile++; }
    else {
      // RUNNING but never reached SUBMITTING: no paid request left the runner. Free the reservation.
      await db.batch([
        db.prepare("UPDATE operations SET state='PLANNED', lease_until=NULL WHERE op_id=? AND state='RUNNING'").bind(o.op_id),
        db.prepare("UPDATE ledger SET state='RELEASED' WHERE op_id=? AND state='RESERVED'").bind(o.op_id),
      ]);
      reclaimed++;
    }
  }
  const polls = await db.prepare("SELECT op_id, provider, provider_request_id FROM operations WHERE state='SUBMITTED'").all();
  return { reclaimed, reconcile, to_poll: polls.results };
}

/** Upstream change: mark everything that depends on an asset STALE (only downstream, R-96). */
export async function invalidateDownstream(db: D1Database, asset_id: string) {
  const rows = await db.prepare(`WITH RECURSIVE down(id) AS (
        SELECT child_id FROM asset_deps WHERE parent_id=?
        UNION SELECT d.child_id FROM asset_deps d JOIN down ON d.parent_id = down.id)
      SELECT id FROM down`).bind(asset_id).all<{ id: string }>();
  const ids = rows.results.map(r => r.id);
  if (!ids.length) return [];
  const ph = ids.map(() => "?").join(",");
  await db.batch([
    db.prepare(`UPDATE assets SET status='STALE' WHERE id IN (${ph}) AND status != 'RETIRED'`).bind(...ids),
    db.prepare(`UPDATE operations SET state='STALE' WHERE result_asset_id IN (${ph})`).bind(...ids),
  ]);
  return ids;
}
