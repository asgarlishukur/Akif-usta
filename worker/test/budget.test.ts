import { describe, expect, it } from "vitest";
import { reserve, commit, recordFixed, usage, setBudget } from "../src/budget";
import { db, cfg, MONTH, planStep } from "./helpers";

describe("Cost Controller (AZN)", () => {
  it("Addendum example: plan 2.00, max 2.60, actual 2.20, next 0.50 -> blocked BEFORE the limit", async () => {
    await planStep("s1", "AZN", 2.0);
    const a = await reserve(db(), cfg(), { op_id: "a", unit: "AZN", amount: 2.2, month: MONTH, step_id: "s1" });
    expect(a.ok).toBe(true);
    await commit(db(), "a", "AZN", 2.2);
    const b = await reserve(db(), cfg(), { op_id: "b", unit: "AZN", amount: 0.5, month: MONTH, step_id: "s1" });
    expect(b.ok).toBe(false);
    if (!b.ok) {
      const v = b.violations.find(v => v.scope === "step")!;
      expect(v.limit).toBeCloseTo(2.6);
      expect(v.used).toBeCloseTo(2.2);
      expect(v.overflow_pct).toBeCloseTo(3.8, 1);
    }
    expect(await usage(db(), "AZN", "step_id=?", ["s1"])).toBeCloseTo(2.2);
  });

  it("planned 0 (or no step budget) is never auto-approved", async () => {
    const r = await reserve(db(), cfg(), { op_id: "z", unit: "AZN", amount: 0.1, month: MONTH, step_id: "unplanned" });
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.violations[0].scope).toBe("zero_plan");
    const r2 = await reserve(db(), cfg(), { op_id: "z2", unit: "AZN", amount: 0.1, month: MONTH });
    expect(r2.ok).toBe(false);
  });

  it("month: auto up to 250, 250-300 only with override, 300 never", async () => {
    await recordFixed(db(), cfg(), "flow", MONTH, 170);
    await setBudget(db(), "AZN", "month_variable", MONTH, null, 1, null);
    // raise variable/week/production/step soft limits so only month limits matter
    await db().prepare("UPDATE budgets SET approved_extra=1000 WHERE scope_type='month_variable'").run();
    await db().prepare("INSERT INTO budgets (unit, scope_type, scope_id, planned, ratio) VALUES ('AZN','step','big',1000,1.3),('AZN','production','p',1000,1),('AZN','week','w',1000,1)").run();
    const base = { unit: "AZN" as const, month: MONTH, step_id: "big", production_id: "p", week_id: "w" };
    expect((await reserve(db(), cfg(), { ...base, op_id: "m1", amount: 80 })).ok).toBe(true);   // 250 total
    const over = await reserve(db(), cfg(), { ...base, op_id: "m2", amount: 10 });              // 260 > 250
    expect(over.ok).toBe(false);
    if (!over.ok) expect(over.violations.map(v => v.scope)).toContain("month_auto");
    expect((await reserve(db(), cfg(), { ...base, op_id: "m3", amount: 49, override: true })).ok).toBe(true); // 299 manual
    const hard = await reserve(db(), cfg(), { ...base, op_id: "m4", amount: 2, override: true });          // 301
    expect(hard.ok).toBe(false);
    if (!hard.ok) expect(hard.violations.find(v => v.scope === "month_hard")?.hard).toBe(true);
  });

  it("weekly 20 and per-piece 2.50 variable limits apply", async () => {
    await planStep("st", "AZN", 100);
    const r = await reserve(db(), cfg(), { op_id: "p1", unit: "AZN", amount: 2.6, month: MONTH, step_id: "st", production_id: "piece1", week_id: "W1" });
    expect(r.ok).toBe(false);
    if (!r.ok) expect(r.violations.map(v => v.scope)).toContain("production");
    for (let i = 0; i < 8; i++) {
      expect((await reserve(db(), cfg(), { op_id: `w${i}`, unit: "AZN", amount: 2.5, month: MONTH, step_id: "st", production_id: `pc${i}`, week_id: "W2" })).ok).toBe(true);
    }
    const ninth = await reserve(db(), cfg(), { op_id: "w9", unit: "AZN", amount: 0.5, month: MONTH, step_id: "st", production_id: "pc9", week_id: "W2" });
    expect(ninth.ok).toBe(false);
    if (!ninth.ok) expect(ninth.violations.map(v => v.scope)).toContain("week_variable");
  });

  it("reservation is idempotent per op", async () => {
    await planStep("si", "AZN", 1);
    const a = await reserve(db(), cfg(), { op_id: "same", unit: "AZN", amount: 1, month: MONTH, step_id: "si" });
    const b = await reserve(db(), cfg(), { op_id: "same", unit: "AZN", amount: 1, month: MONTH, step_id: "si" });
    expect(a.ok && b.ok && b.existing).toBe(true);
    expect(await usage(db(), "AZN", "step_id=?", ["si"])).toBe(1);
  });
});

describe("Credit Controller (Flow)", () => {
  it("is separate from AZN and has its own 130% step rule and monthly 10000 cap", async () => {
    await planStep("c1", "CREDIT", 100);
    expect((await reserve(db(), cfg(), { op_id: "c-a", unit: "CREDIT", amount: 120, month: MONTH, step_id: "c1" })).ok).toBe(true);
    const over = await reserve(db(), cfg(), { op_id: "c-b", unit: "CREDIT", amount: 11, month: MONTH, step_id: "c1" }); // 131 > 130
    expect(over.ok).toBe(false);
    expect(await usage(db(), "AZN", "month=?", [MONTH])).toBe(0);
    await planStep("c2", "CREDIT", 20000);
    const cap = await reserve(db(), cfg(), { op_id: "c-c", unit: "CREDIT", amount: 9900, month: MONTH, step_id: "c2", override: true });
    expect(cap.ok).toBe(false);
    if (!cap.ok) expect(cap.violations[0].scope).toBe("credits_month");
  });
});
