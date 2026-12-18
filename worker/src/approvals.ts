// Manual approvals: scoped and one-time (R-88). Every decision goes to the audit log.
import type { Unit, Violation } from "./budget";

export type ApprovalAction = "allow_op" | "raise_scope" | "cheaper_model" | "hold_scene" | "stop";

export function newToken(): string {
  return crypto.randomUUID().replace(/-/g, "").slice(0, 12);
}

export async function createApproval(db: D1Database, op_id: string, unit: Unit, violations: Violation[], details: Record<string, unknown>) {
  // One open approval per op+unit: reuse it instead of spamming new cards.
  const open = await db.prepare("SELECT token FROM approvals WHERE op_id=? AND unit=? AND state='PENDING'").bind(op_id, unit).first<{ token: string }>();
  if (open) return open.token;
  const token = newToken();
  const main = violations[0];
  await db.prepare("INSERT INTO approvals (token, kind, op_id, unit, scope_type, scope_id, amount, details_json) VALUES (?, 'budget', ?, ?, ?, ?, ?, ?)")
    .bind(token, op_id, unit, main.scope, main.scope_id, Math.max(0, main.used + main.next - main.limit), JSON.stringify({ violations, ...details })).run();
  return token;
}

export interface Decision { token: string; action: ApprovalAction; amount?: number; actor: string; }

/** Applies the user's decision. Hard limits can never be approved here. */
export async function decide(db: D1Database, d: Decision) {
  const a = await db.prepare("SELECT * FROM approvals WHERE token=?").bind(d.token).first<any>();
  if (!a) throw new Error("unknown approval");
  if (a.state !== "PENDING") return { ok: false, reason: `already ${a.state}` };
  const details = JSON.parse(a.details_json || "{}");
  const hard = (details.violations || []).some((v: Violation) => v.hard);
  if (hard && (d.action === "allow_op" || d.action === "raise_scope")) {
    return { ok: false, reason: "hard_limit" };
  }
  const stmts: D1PreparedStatement[] = [];
  let newState = "DECIDED";
  if (d.action === "allow_op") {
    newState = "APPROVED"; // consumed (state USED) by the next successful reservation of this op
  } else if (d.action === "raise_scope") {
    const amount = d.amount ?? a.amount;
    if (!(amount > 0)) throw new Error("amount required");
    const scopeType = a.scope_type === "month_auto" ? "month" : a.scope_type === "week_variable" ? "week" : a.scope_type === "zero_plan" ? "step" : a.scope_type;
    stmts.push(db.prepare(`INSERT INTO budgets (unit, scope_type, scope_id, planned, ratio, approved_extra) VALUES (?, ?, ?, NULL, 1, ?)
       ON CONFLICT(unit, scope_type, scope_id) DO UPDATE SET approved_extra = approved_extra + excluded.approved_extra`)
      .bind(a.unit, scopeType, a.scope_id, amount));
    newState = "USED";
  }
  stmts.push(db.prepare("UPDATE approvals SET state=?, used_at=CASE WHEN ?='USED' THEN strftime('%Y-%m-%dT%H:%M:%SZ','now') ELSE NULL END WHERE token=? AND state='PENDING'")
    .bind(newState, newState, d.token));
  stmts.push(db.prepare("INSERT INTO audit_log (actor, action, before_json, after_json, reason) VALUES (?, ?, ?, ?, ?)")
    .bind(d.actor, `approval:${d.action}`, JSON.stringify(a), JSON.stringify({ state: newState, amount: d.amount ?? null }), null));
  await db.batch(stmts);
  return { ok: true, state: newState, op_id: a.op_id };
}

export async function hasOpOverride(db: D1Database, op_id: string, unit: string) {
  const r = await db.prepare("SELECT token FROM approvals WHERE op_id=? AND unit=? AND state='APPROVED'").bind(op_id, unit).first<{ token: string }>();
  return r?.token ?? null;
}

export async function consumeOverride(db: D1Database, token: string) {
  await db.prepare("UPDATE approvals SET state='USED', used_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE token=? AND state='APPROVED'").bind(token).run();
}
