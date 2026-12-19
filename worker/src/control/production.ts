// Production control from Telegram: pause, resume, cancel, retry, history, errors (R-241). Every change is audited.
import { release } from "../budget";

const now = "strftime('%Y-%m-%dT%H:%M:%SZ','now')";
const audit = (db: D1Database, action: string, after: unknown, actor = "owner") =>
  db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, ?, ?)").bind(actor, action, JSON.stringify(after));

export const FINAL = new Set(["DONE", "CANCELLED"]);

export async function getProduction(db: D1Database, id: string) {
  return db.prepare("SELECT * FROM productions WHERE id=?").bind(id).first<any>();
}

export async function activeProduction(db: D1Database) {
  return db.prepare("SELECT * FROM productions WHERE state NOT IN ('DONE','CANCELLED') ORDER BY started_at DESC LIMIT 1").first<any>();
}

export async function pauseProduction(db: D1Database, id: string, reason = "PAUSED_HUMAN", actor = "owner") {
  const p = await getProduction(db, id);
  if (!p) return { ok: false, reason: "unknown_production" };
  if (FINAL.has(p.state)) return { ok: false, reason: `final_${p.state}` };
  if (p.state.startsWith("PAUSED")) return { ok: true, already: true, state: p.state };
  await db.batch([
    db.prepare("UPDATE productions SET prev_state=state, state=? WHERE id=? AND state NOT LIKE 'PAUSED%'").bind(reason, id),
    audit(db, "production:pause", { id, reason }, actor),
  ]);
  return { ok: true, state: reason };
}

/** Resume never skips a budget stop: PAUSED_BUDGET_APPROVAL resumes only when no budget approval is pending. */
export async function resumeProduction(db: D1Database, id: string, actor = "owner") {
  const p = await getProduction(db, id);
  if (!p) return { ok: false, reason: "unknown_production" };
  if (!p.state.startsWith("PAUSED")) return { ok: true, already: true, state: p.state };
  if (p.state === "PAUSED_BUDGET_APPROVAL") {
    const open = await db.prepare(`SELECT COUNT(*) AS n FROM approvals a JOIN operations o ON o.op_id=a.op_id
      WHERE a.state='PENDING' AND o.production_id=?`).bind(id).first<{ n: number }>();
    if ((open?.n ?? 0) > 0) return { ok: false, reason: "budget_approval_pending" };
    const flagged = await db.prepare("SELECT COUNT(*) AS n FROM footage_receipts WHERE production_id=? AND state='RECEIVED' AND note LIKE 'over_budget%'").bind(id).first<{ n: number }>();
    if ((flagged?.n ?? 0) > 0 && actor !== "owner") return { ok: false, reason: "credit_overrun_needs_owner" };
  }
  const to = p.prev_state && !p.prev_state.startsWith("PAUSED") ? p.prev_state : "RUNNING";
  await db.batch([
    db.prepare("UPDATE productions SET state=?, prev_state=NULL WHERE id=?").bind(to, id),
    audit(db, "production:resume", { id, to }, actor),
  ]);
  return { ok: true, state: to };
}

/** Cancel releases reservations that never reached a provider. Submitted/uncertain ones stay for reconciliation. */
export async function cancelProduction(db: D1Database, id: string, actor = "owner") {
  const p = await getProduction(db, id);
  if (!p) return { ok: false, reason: "unknown_production" };
  if (FINAL.has(p.state)) return { ok: true, already: true, state: p.state };
  const ops = (await db.prepare("SELECT op_id, state FROM operations WHERE production_id=? AND state IN ('PLANNED','PAUSED_BUDGET','PAUSED_CREDIT','RUNNING')").bind(id).all<any>()).results;
  for (const o of ops) { await release(db, o.op_id, "AZN"); await release(db, o.op_id, "CREDIT"); }
  await db.batch([
    db.prepare(`UPDATE operations SET state='CANCELLED', lease_until=NULL, updated_at=${now} WHERE production_id=? AND state IN ('PLANNED','PAUSED_BUDGET','PAUSED_CREDIT','RUNNING')`).bind(id),
    db.prepare(`UPDATE productions SET prev_state=state, state='CANCELLED', finished_at=${now} WHERE id=?`).bind(id),
    db.prepare("UPDATE steps SET state='CANCELLED' WHERE production_id=? AND state NOT IN ('DONE')").bind(id),
    audit(db, "production:cancel", { id, released_ops: ops.length }, actor),
  ]);
  const uncertain = await db.prepare("SELECT COUNT(*) AS n FROM operations WHERE production_id=? AND state IN ('SUBMITTING','SUBMITTED','NEEDS_RECONCILIATION')").bind(id).first<{ n: number }>();
  return { ok: true, state: "CANCELLED", released: ops.length, open_paid_ops: uncertain?.n ?? 0 };
}

/** Retry a failed step. A paid operation with an unknown outcome is never retried (CLAUDE.md §2.5). */
export async function retryStep(db: D1Database, production_id: string, step_id: string | null, actor = "owner") {
  const s = step_id
    ? await db.prepare("SELECT * FROM steps WHERE id=? AND production_id=?").bind(step_id, production_id).first<any>()
    : await db.prepare("SELECT * FROM steps WHERE production_id=? AND state='FAILED' ORDER BY ord LIMIT 1").bind(production_id).first<any>();
  if (!s) return { ok: false, reason: "no_failed_step" };
  if (s.state !== "FAILED") return { ok: false, reason: `step_${s.state}` };
  if (s.op_id) {
    const op = await db.prepare("SELECT state, est_azn, est_credits, regen_allowed FROM operations WHERE op_id=?").bind(s.op_id).first<any>();
    if (op && ["SUBMITTING", "SUBMITTED", "NEEDS_RECONCILIATION", "STALE"].includes(op.state)) return { ok: false, reason: "paid_outcome_unknown" };
    // A failed paid operation is re-run only after the owner allows it (gateway regen_allowed, R-92): no automatic paid retry.
    if (op && op.state === "FAILED" && (op.est_azn > 0 || op.est_credits > 0) && !op.regen_allowed) return { ok: false, reason: "paid_retry_needs_approval" };
  }
  await db.batch([
    db.prepare("UPDATE steps SET state='PENDING', attempts=attempts+1, error=NULL WHERE id=? AND state='FAILED'").bind(s.id),
    db.prepare("UPDATE productions SET state=CASE WHEN state='FAILED' THEN 'RUNNING' ELSE state END, last_error=NULL WHERE id=?").bind(production_id),
    audit(db, "step:retry", { production_id, step: s.id }, actor),
  ]);
  return { ok: true, step: s.id };
}

export async function failStep(db: D1Database, production_id: string, step_id: string, error: string, actor = "runner") {
  const e = error.slice(0, 300);
  await db.batch([
    db.prepare("UPDATE steps SET state='FAILED', error=? WHERE id=?").bind(e, step_id),
    db.prepare("UPDATE productions SET last_error=? WHERE id=?").bind(e, production_id),
    audit(db, "step:fail", { production_id, step: step_id, error: e }, actor),
  ]);
}

const ACTION_AZ: Record<string, string> = {
  "production:pause": "⏸ dayandırıldı", "production:resume": "▶️ davam etdi", "production:cancel": "✖️ ləğv edildi",
  "step:retry": "🔁 addım təkrar növbədə", "step:fail": "❌ addım uğursuz", "version:approve": "✅ versiya təsdiqləndi",
  "version:restore": "↩️ versiya bərpa edildi", "version:create": "🆕 yeni versiya", "footage:received": "📥 klip qəbul edildi",
  "credits:recorded": "💳 kredit qeyd edildi", "correction:request": "🔧 düzəliş istəndi",
};

export async function history(db: D1Database, production_id: string, limit = 12) {
  const rows = (await db.prepare(`SELECT ts, action, after_json FROM audit_log WHERE after_json LIKE ? OR after_json LIKE ? ORDER BY id DESC LIMIT ?`)
    .bind(`%"${production_id}"%`, `%${production_id}\\_%`, limit).all<any>()).results;
  return rows.map(r => ({ ts: r.ts, text: ACTION_AZ[r.action] ?? r.action }));
}

export async function errors(db: D1Database, production_id: string) {
  const steps = (await db.prepare("SELECT name, error FROM steps WHERE production_id=? AND state='FAILED'").bind(production_id).all<any>()).results;
  const ops = (await db.prepare("SELECT kind, state, error FROM operations WHERE production_id=? AND state IN ('FAILED','NEEDS_RECONCILIATION','STALE')").bind(production_id).all<any>()).results;
  const corr = (await db.prepare(`SELECT c.kind, c.block_reason FROM corrections c JOIN scene_versions v ON v.id=c.base_version_id
    WHERE v.production_id=? AND c.state IN ('BLOCKED','FAILED') ORDER BY c.updated_at DESC LIMIT 5`).bind(production_id).all<any>()).results;
  return { steps, ops, corrections: corr };
}
