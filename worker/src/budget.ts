// Cost Controller (unit AZN) and Credit Controller (unit CREDIT): one engine, separate ledgers and limits.
// Atomicity: the reservation is ONE conditional INSERT ... SELECT whose WHERE clause checks every scope.
// D1 executes statements serially per database, so two parallel reservations can never both pass a limit.
import type { BudgetConfig } from "./config";

export type Unit = "AZN" | "CREDIT";

export interface ReserveRequest {
  op_id: string;
  unit: Unit;
  amount: number;            // conservative maximum estimate
  month: string;             // YYYY-MM
  production_id?: string | null;
  step_id?: string | null;
  scene_id?: string | null;
  week_id?: string | null;
  fixed?: boolean;           // fixed cost (subscription): counts only for month totals
  override?: boolean;        // one-time manual approval for this operation: skips all soft limits, never the hard one
}

export interface Violation {
  scope: string;             // step | scene | production | week_variable | month_variable | month_auto | month_hard | credits_month | zero_plan
  scope_id: string | null;
  limit: number;
  used: number;              // committed + reserved in flight
  next: number;
  overflow_pct: number;      // how far (used + next) goes beyond limit, in % of limit
  hard: boolean;             // cannot be approved, only changed in config
}

export const USED = `COALESCE(SUM(CASE WHEN state IN ('RESERVED','UNCERTAIN') THEN reserved WHEN state='COMMITTED' THEN actual ELSE 0 END),0)`;

interface Check { scope: string; scope_id: string | null; where: string; args: unknown[]; limit: number; hard: boolean; }

const r2 = (x: number) => Math.round(x * 10000) / 10000;

async function budgetRow(db: D1Database, unit: Unit, scope_type: string, scope_id: string) {
  return db.prepare("SELECT planned, ratio, hard_limit, approved_extra FROM budgets WHERE unit=? AND scope_type=? AND scope_id=?")
    .bind(unit, scope_type, scope_id).first<{ planned: number | null; ratio: number; hard_limit: number | null; approved_extra: number }>();
}

function limitOf(row: { planned: number | null; ratio: number; hard_limit: number | null; approved_extra: number }): number {
  const base = row.planned != null ? row.planned * row.ratio : (row.hard_limit ?? 0);
  return r2(base + (row.approved_extra || 0));
}

/** Builds the list of limits that apply to a reservation. Missing step budget => planned 0 => manual approval (R-66). */
export async function checksFor(db: D1Database, cfg: BudgetConfig, q: ReserveRequest): Promise<{ checks: Check[]; zeroPlan: boolean }> {
  const checks: Check[] = [];
  let zeroPlan = false;
  const u = q.unit;

  if (u === "AZN") {
    // Hard monthly limit: always, also for overrides and fixed costs.
    checks.push({ scope: "month_hard", scope_id: q.month, where: "unit='AZN' AND month=?", args: [q.month], limit: cfg.month_hard, hard: true });
  } else {
    const m = await budgetRow(db, u, "month", q.month);
    checks.push({ scope: "credits_month", scope_id: q.month, where: "unit='CREDIT' AND month=?", args: [q.month], limit: r2(cfg.credits_month + (m?.approved_extra || 0)), hard: true });
  }
  if (q.override || q.fixed) return { checks, zeroPlan };

  if (u === "AZN") {
    const m = await budgetRow(db, u, "month", q.month);
    const auto = Math.min(cfg.month_auto + (m?.approved_extra || 0), cfg.month_hard);
    checks.push({ scope: "month_auto", scope_id: q.month, where: "unit='AZN' AND month=?", args: [q.month], limit: r2(auto), hard: false });
    const mv = await budgetRow(db, u, "month_variable", q.month);
    checks.push({ scope: "month_variable", scope_id: q.month, where: "unit='AZN' AND fixed=0 AND month=?", args: [q.month], limit: r2(cfg.month_variable + (mv?.approved_extra || 0)), hard: false });
    if (q.week_id) {
      const w = await budgetRow(db, u, "week", q.week_id);
      checks.push({ scope: "week_variable", scope_id: q.week_id, where: "unit='AZN' AND fixed=0 AND week_id=?", args: [q.week_id], limit: w ? limitOf(w) : cfg.week_variable, hard: false });
    }
    if (q.production_id) {
      const p = await budgetRow(db, u, "production", q.production_id);
      checks.push({ scope: "production", scope_id: q.production_id, where: "unit='AZN' AND fixed=0 AND production_id=?", args: [q.production_id], limit: p ? limitOf(p) : cfg.piece_variable, hard: false });
    }
  } else {
    if (q.week_id) {
      const w = await budgetRow(db, u, "week", q.week_id);
      if (w) checks.push({ scope: "week", scope_id: q.week_id, where: "unit='CREDIT' AND week_id=?", args: [q.week_id], limit: limitOf(w), hard: false });
    }
    if (q.production_id) {
      const p = await budgetRow(db, u, "production", q.production_id);
      if (p) checks.push({ scope: "production", scope_id: q.production_id, where: "unit='CREDIT' AND production_id=?", args: [q.production_id], limit: limitOf(p), hard: false });
    }
  }
  if (q.scene_id) {
    const s = await budgetRow(db, u, "scene", q.scene_id);
    if (s) checks.push({ scope: "scene", scope_id: q.scene_id, where: `unit='${u}' AND scene_id=?`, args: [q.scene_id], limit: limitOf(s), hard: false });
  }
  if (q.step_id) {
    const s = await budgetRow(db, u, "step", q.step_id);
    if (!s || !s.planned) {
      if (q.amount > 0 && !(s && s.approved_extra > 0)) zeroPlan = true;
      if (s) checks.push({ scope: "step", scope_id: q.step_id, where: `unit='${u}' AND step_id=?`, args: [q.step_id], limit: limitOf(s), hard: false });
    } else {
      checks.push({ scope: "step", scope_id: q.step_id, where: `unit='${u}' AND step_id=?`, args: [q.step_id], limit: limitOf(s), hard: false });
    }
  } else if (q.amount > 0) {
    zeroPlan = true; // paid work must belong to a planned step
  }
  return { checks, zeroPlan };
}

export type ReserveResult =
  | { ok: true; ledger_id: number; existing: boolean }
  | { ok: false; violations: Violation[] };

export async function reserve(db: D1Database, cfg: BudgetConfig, q: ReserveRequest): Promise<ReserveResult> {
  if (!(q.amount >= 0)) throw new Error("amount must be >= 0");
  const prior = await db.prepare("SELECT id, state FROM ledger WHERE op_id=? AND unit=?").bind(q.op_id, q.unit).first<{ id: number; state: string }>();
  if (prior && prior.state !== "RELEASED") return { ok: true, ledger_id: prior.id, existing: true };
  if (prior) await db.prepare("DELETE FROM ledger WHERE id=?").bind(prior.id).run();

  const { checks, zeroPlan } = await checksFor(db, cfg, q);
  if (zeroPlan) {
    return { ok: false, violations: [{ scope: "zero_plan", scope_id: q.step_id ?? null, limit: 0, used: 0, next: q.amount, overflow_pct: 100, hard: false }] };
  }
  const conds = checks.map(c => `((SELECT ${USED} FROM ledger WHERE ${c.where}) + ? <= ? + 1e-9)`);
  const condArgs = checks.flatMap(c => [...c.args, q.amount, c.limit]);
  const sql = `INSERT INTO ledger (op_id, unit, fixed, production_id, step_id, scene_id, week_id, month, state, reserved, source)
     SELECT ?, ?, ?, ?, ?, ?, ?, ?, 'RESERVED', ?, 'estimate' WHERE ${conds.length ? conds.join(" AND ") : "1"}`;
  const res = await db.prepare(sql).bind(
    q.op_id, q.unit, q.fixed ? 1 : 0, q.production_id ?? null, q.step_id ?? null, q.scene_id ?? null, q.week_id ?? null, q.month, q.amount,
    ...condArgs).run();
  if (res.meta.changes === 1) return { ok: true, ledger_id: Number(res.meta.last_row_id), existing: false };

  // Explain which limits would be crossed (read-only, after the fact).
  const violations: Violation[] = [];
  for (const c of checks) {
    const row = await db.prepare(`SELECT ${USED} AS used FROM ledger WHERE ${c.where}`).bind(...c.args).first<{ used: number }>();
    const used = r2(row?.used ?? 0);
    if (used + q.amount > c.limit + 1e-9) {
      violations.push({ scope: c.scope, scope_id: c.scope_id, limit: c.limit, used, next: q.amount,
        overflow_pct: c.limit > 0 ? Math.round(((used + q.amount - c.limit) / c.limit) * 1000) / 10 : 100, hard: c.hard });
    }
  }
  if (!violations.length) violations.push({ scope: "concurrent", scope_id: null, limit: 0, used: 0, next: q.amount, overflow_pct: 0, hard: false });
  return { ok: false, violations };
}

/** Replaces the reservation with the actual cost. Unknown actual => keep the conservative maximum. */
export async function commit(db: D1Database, op_id: string, unit: Unit, actual: number | null, source = "provider") {
  return db.prepare("UPDATE ledger SET state='COMMITTED', actual=COALESCE(?, reserved), source=?, settled_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE op_id=? AND unit=? AND state IN ('RESERVED','UNCERTAIN')")
    .bind(actual, actual == null ? "estimate" : source, op_id, unit).run();
}

export async function release(db: D1Database, op_id: string, unit: Unit) {
  return db.prepare("UPDATE ledger SET state='RELEASED', settled_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE op_id=? AND unit=? AND state='RESERVED'")
    .bind(op_id, unit).run();
}

export async function markUncertain(db: D1Database, op_id: string, unit: Unit) {
  return db.prepare("UPDATE ledger SET state='UNCERTAIN' WHERE op_id=? AND unit=? AND state='RESERVED'").bind(op_id, unit).run();
}

/** Later correction from the provider bill or the user's Flow balance. Always audited. */
export async function reconcile(db: D1Database, op_id: string, unit: Unit, actual: number, actor: string, reason: string) {
  const before = await db.prepare("SELECT * FROM ledger WHERE op_id=? AND unit=?").bind(op_id, unit).first();
  if (!before) throw new Error("no ledger row");
  await db.batch([
    db.prepare("UPDATE ledger SET state='COMMITTED', actual=?, source='reconciled', settled_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE op_id=? AND unit=?").bind(actual, op_id, unit),
    db.prepare("INSERT INTO audit_log (actor, action, before_json, after_json, reason) VALUES (?, 'reconcile', ?, ?, ?)")
      .bind(actor, JSON.stringify(before), JSON.stringify({ op_id, unit, actual }), reason),
  ]);
}

/** Fixed monthly cost (e.g. Flow subscription). Counts against month_auto/month_hard only. Idempotent per month. */
export async function recordFixed(db: D1Database, cfg: BudgetConfig, key: string, month: string, amount: number) {
  const r = await reserve(db, cfg, { op_id: `fixed:${key}:${month}`, unit: "AZN", amount, month, fixed: true });
  if (r.ok && !r.existing) await commit(db, `fixed:${key}:${month}`, "AZN", amount, "fixed");
  return r;
}

export async function usage(db: D1Database, unit: Unit, where: string, args: unknown[]): Promise<number> {
  const row = await db.prepare(`SELECT ${USED} AS used FROM ledger WHERE unit=? AND ${where}`).bind(unit, ...args).first<{ used: number }>();
  return r2(row?.used ?? 0);
}

export async function setBudget(db: D1Database, unit: Unit, scope_type: string, scope_id: string, planned: number | null, ratio: number, hard_limit: number | null = null) {
  return db.prepare(`INSERT INTO budgets (unit, scope_type, scope_id, planned, ratio, hard_limit) VALUES (?,?,?,?,?,?)
     ON CONFLICT(unit, scope_type, scope_id) DO UPDATE SET planned=excluded.planned, ratio=excluded.ratio, hard_limit=excluded.hard_limit`)
    .bind(unit, scope_type, scope_id, planned, ratio, hard_limit).run();
}
