// Manual Higgsfield generation (D-48): budget approval before the package, clip intake from Telegram,
// actual credits recorded against the reservation (R-241, R-280). Telegram file limits: R-253.
import type { BudgetConfig } from "../config";
import * as gw from "../gateway";
import { USED } from "../budget";
import { pauseProduction } from "./production";

// Telegram cloud Bot API: a bot can download files up to 20 MB (getFile) and upload up to 50 MB.
// Bigger clips are recorded (credits still count) but must reach storage another way (fallback below).
export const TG_DOWNLOAD_MAX = 20 * 1024 * 1024;
export const TG_UPLOAD_MAX = 50 * 1024 * 1024;

export interface ClipFile { file_id: string; file_unique_id: string; file_size?: number; duration?: number; width?: number; height?: number; mime_type?: string }

/** Reserves the expected credits of one scene package through the Gateway. Over a limit -> approval card, nothing reserved. */
export async function reservePackage(db: D1Database, cfg: BudgetConfig, q: { production_id: string; scene_id: string; credits: number; month: string; week_id?: string; attempt?: number }) {
  return gw.begin(db, cfg, {
    idem_key: `pkg:${q.scene_id}:${q.attempt ?? 1}`, kind: "higgsfield_manual", production_id: q.production_id, scene_id: q.scene_id,
    step_id: `${q.production_id}:generation`, week_id: q.week_id, month: q.month, provider: "higgsfield", model: "muse-video-2.0",
    est_credits: q.credits, lease_sec: 14 * 86400,
  });
}

export async function receiveClip(db: D1Database, q: { production_id: string | null; scene_id: string; file: ClipFile; expected_s?: number | null }) {
  const f = q.file;
  const dup = await db.prepare("SELECT * FROM footage_receipts WHERE tg_file_unique_id=?").bind(f.file_unique_id).first<any>();
  if (dup) return { ok: true, duplicate: true, receipt: dup, warnings: [] as string[] };
  const warnings: string[] = [];
  const tooBig = (f.file_size ?? 0) > TG_DOWNLOAD_MAX;
  if (tooBig) warnings.push("too_big_for_bot");
  if (f.duration != null && (f.duration < 1 || (q.expected_s != null && Math.abs(f.duration - q.expected_s) > 2))) warnings.push("invalid_duration");
  if (f.width && f.height && f.width < f.height) warnings.push("portrait_clip_master_is_16x9");
  const id = `${q.scene_id}_R${crypto.randomUUID().slice(0, 6)}`;
  await db.batch([
    db.prepare(`INSERT INTO footage_receipts (id, production_id, scene_id, tg_file_id, tg_file_unique_id, size_bytes, duration_s, width, height, mime, state, note)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?)`).bind(id, q.production_id, q.scene_id, f.file_id, f.file_unique_id, f.file_size ?? null, f.duration ?? null,
      f.width ?? null, f.height ?? null, f.mime_type ?? null, tooBig ? "TOO_BIG_FOR_BOT" : "RECEIVED", warnings.join(",") || null),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES ('owner', 'footage:received', ?)").bind(JSON.stringify({ id, production_id: q.production_id, scene_id: q.scene_id, warnings })),
  ]);
  return { ok: true, duplicate: false, receipt: await db.prepare("SELECT * FROM footage_receipts WHERE id=?").bind(id).first<any>(), warnings };
}

export type CreditKind = "paid" | "promo" | "failed_paid";

/**
 * Records credits really spent in Higgsfield for one clip. Idempotent per receipt.
 * The spend already happened, so it is always recorded truthfully; an overrun pauses the production
 * (PAUSED_BUDGET_APPROVAL) instead of hiding it. Promo credits are tracked in their own unit and never
 * count against the paid budget.
 */
export async function recordCredits(db: D1Database, cfg: BudgetConfig, receipt_id: string, credits: number, kind: CreditKind, month: string, actor = "owner") {
  if (!(credits >= 0) || credits > 100000) return { ok: false, reason: "bad_amount" };
  const r = await db.prepare("SELECT * FROM footage_receipts WHERE id=?").bind(receipt_id).first<any>();
  if (!r) return { ok: false, reason: "unknown_receipt" };
  if (r.credits != null) return { ok: true, already: true, credits: r.credits, kind: r.credit_kind, flags: [] as string[] };
  const flags: string[] = [];
  const stmts: D1PreparedStatement[] = [];
  let reserved: number | null = null;
  if (kind === "promo") {
    stmts.push(db.prepare(`INSERT INTO ledger (op_id, unit, production_id, scene_id, month, state, reserved, actual, source, note, settled_at)
      VALUES (?, 'PROMO_CREDIT', ?, ?, ?, 'COMMITTED', 0, ?, 'promo', ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))`)
      .bind(`manual:${receipt_id}`, r.production_id, r.scene_id, month, credits, `receipt ${receipt_id}`));
  } else {
    // Package reservation for this scene (if the owner approved the package budget first)
    const op = await db.prepare(`SELECT o.op_id, l.reserved FROM operations o JOIN ledger l ON l.op_id=o.op_id AND l.unit='CREDIT'
      WHERE o.scene_id=? AND o.kind='higgsfield_manual' AND o.state='RUNNING' AND l.state='RESERVED' ORDER BY o.created_at LIMIT 1`).bind(r.scene_id).first<any>();
    if (op) {
      reserved = op.reserved;
      stmts.push(db.prepare("UPDATE operations SET state='SUCCEEDED', lease_until=NULL, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE op_id=?").bind(op.op_id));
      stmts.push(db.prepare(`UPDATE ledger SET state='COMMITTED', actual=?, source=?, note=?, settled_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE op_id=? AND unit='CREDIT'`)
        .bind(credits, kind === "failed_paid" ? "manual_failed" : "manual", `receipt ${receipt_id}`, op.op_id));
    } else {
      flags.push("no_approved_package_budget");
      stmts.push(db.prepare(`INSERT INTO ledger (op_id, unit, production_id, scene_id, month, state, reserved, actual, source, note, settled_at)
        VALUES (?, 'CREDIT', ?, ?, ?, 'COMMITTED', 0, ?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ','now'))`)
        .bind(`manual:${receipt_id}`, r.production_id, r.scene_id, month, credits, kind === "failed_paid" ? "manual_failed" : "manual", `receipt ${receipt_id}`));
    }
  }
  stmts.push(db.prepare("UPDATE footage_receipts SET credits=?, credit_kind=?, state=CASE WHEN ?='failed_paid' THEN 'REJECTED' ELSE state END WHERE id=? AND credits IS NULL")
    .bind(credits, kind, kind, receipt_id));
  stmts.push(db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, 'credits:recorded', ?)")
    .bind(actor, JSON.stringify({ receipt_id, production_id: r.production_id, credits, kind, reserved })));
  await db.batch(stmts);

  if (kind !== "promo") {
    if (reserved != null && credits > reserved * cfg.credit_ratio + 1e-9) flags.push("unexpected_credit_consumption");
    const used = await db.prepare(`SELECT ${USED} AS u FROM ledger WHERE unit='CREDIT' AND month=?`).bind(month).first<{ u: number }>();
    if ((used?.u ?? 0) > cfg.credits_month + 1e-9) flags.push("monthly_credit_limit_exceeded");
    if (flags.some(f => f !== "no_approved_package_budget") && r.production_id) {
      await db.prepare("UPDATE footage_receipts SET note=COALESCE(note || ',', '') || 'over_budget' WHERE id=?").bind(receipt_id).run();
      await pauseProduction(db, r.production_id, "PAUSED_BUDGET_APPROVAL", "system");
    }
  }
  return { ok: true, already: false, credits, kind, reserved, flags };
}

export const TOO_BIG_HELP_AZ =
  "📦 Fayl 20 MB-dan böyükdür: Telegram botları belə faylı yükləyə bilmir. Kredit qeydi yenə aparılır.\n" +
  "Yollar: 1) Higgsfield-dən 720p yükləyib yenidən göndərin (adətən 10 san ≈ 5-15 MB); " +
  "2) Faylı \"sıxılmış video\" kimi göndərin (Telegram özü kiçildir, keyfiyyət bir az düşür); " +
  "3) R2 aktivləşəndən sonra bot sizə birbaşa yükləmə linki verəcək.";
