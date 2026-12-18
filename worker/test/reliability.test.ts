// ARCHITECTURE §7: mandatory reliability tests. No paid provider may be connected until these pass.
import { describe, expect, it } from "vitest";
import { env } from "cloudflare:test";
import { reserve, usage } from "../src/budget";
import * as gw from "../src/gateway";
import { decide } from "../src/approvals";
import { db, cfg, MONTH, planStep } from "./helpers";

describe("1. parallel reservations never exceed a limit", () => {
  it("50 concurrent reservations, room for exactly 13", async () => {
    await planStep("par", "AZN", 10, 1.3); // limit 13.0
    await db().prepare("INSERT INTO budgets (unit, scope_type, scope_id, planned, ratio) VALUES ('AZN','production','pp',100,1),('AZN','week','ww',100,1)").run();
    const results = await Promise.all(Array.from({ length: 50 }, (_, i) =>
      reserve(db(), cfg(), { op_id: `par${i}`, unit: "AZN", amount: 1, month: MONTH, step_id: "par", production_id: "pp", week_id: "ww" })));
    expect(results.filter(r => r.ok).length).toBe(13);
    expect(await usage(db(), "AZN", "step_id=?", ["par"])).toBe(13);
  });
});

describe("2. batch is all-or-nothing", () => {
  it("a failing statement rolls back the whole batch", async () => {
    await db().prepare("INSERT INTO ledger (op_id, unit, month, state, reserved) VALUES ('x','AZN',?, 'RESERVED', 1)").bind(MONTH).run();
    await expect(db().batch([
      db().prepare("UPDATE ledger SET state='COMMITTED', actual=1 WHERE op_id='x'"),
      db().prepare("INSERT INTO ledger (op_id, unit, month, state) VALUES ('x','AZN',?, 'RESERVED')").bind(MONTH), // violates unique(op_id,unit)
    ])).rejects.toThrow();
    const row = await db().prepare("SELECT state FROM ledger WHERE op_id='x'").first<{ state: string }>();
    expect(row?.state).toBe("RESERVED");
  });
});

describe("3. idempotency", () => {
  it("two parallel begins with the same key: exactly one runs", async () => {
    await planStep("idem", "AZN", 5);
    const q = { idem_key: "scene03/clip/v1", kind: "clip", month: MONTH, step_id: "idem", est_azn: 1 };
    const [a, b] = await Promise.all([gw.begin(db(), cfg(), q), gw.begin(db(), cfg(), q)]);
    expect([a.action, b.action].sort()).toEqual(["run", "wait"]);
    expect(await usage(db(), "AZN", "step_id=?", ["idem"])).toBe(1);
  });

  it("a finished result is reused, never paid again (Scene 01/02 kept, Scene 03 resumed)", async () => {
    await planStep("sc", "AZN", 10);
    for (const s of ["01", "02"]) {
      const r = await gw.begin(db(), cfg(), { idem_key: `img/${s}`, kind: "image", month: MONTH, step_id: "sc", est_azn: 1 });
      await gw.submitting(db(), r.op_id); await gw.submitted(db(), r.op_id, `req-${s}`);
      await gw.succeed(db(), r.op_id, `asset-${s}`, { AZN: 0.8 });
    }
    const s3 = await gw.begin(db(), cfg(), { idem_key: "img/03", kind: "image", month: MONTH, step_id: "sc", est_azn: 1 });
    await gw.fail(db(), s3.op_id, "provider 500", "none");
    // resume the whole step
    const again = await Promise.all(["01", "02", "03"].map(s => gw.begin(db(), cfg(), { idem_key: `img/${s}`, kind: "image", month: MONTH, step_id: "sc", est_azn: 1 })));
    expect(again.map(r => r.action)).toEqual(["cached", "cached", "needs_human"]); // failed one needs explicit permission
    await gw.allowRegen(db(), s3.op_id, "owner");
    expect((await gw.begin(db(), cfg(), { idem_key: "img/03", kind: "image", month: MONTH, step_id: "sc", est_azn: 1 })).action).toBe("run");
    expect(await usage(db(), "AZN", "step_id=?", ["sc"])).toBeCloseTo(2.6); // 0.8 + 0.8 + 1 reserved
  });
});

describe("4. runner dies", () => {
  it("before submitting: work is re-claimable and the reservation is released", async () => {
    await planStep("crash", "AZN", 5);
    const r = await gw.begin(db(), cfg(), { idem_key: "k1", kind: "clip", month: MONTH, step_id: "crash", est_azn: 1, lease_sec: -1 });
    expect(r.action).toBe("run");
    const rec = await gw.recover(db());
    expect(rec.reclaimed).toBe(1);
    expect(await usage(db(), "AZN", "step_id=?", ["crash"])).toBe(0);
    expect((await gw.begin(db(), cfg(), { idem_key: "k1", kind: "clip", month: MONTH, step_id: "crash", est_azn: 1 })).action).toBe("run");
  });

  it("after submitting but before an id: NEEDS_RECONCILIATION, never paid twice", async () => {
    await planStep("crash2", "AZN", 5);
    const r = await gw.begin(db(), cfg(), { idem_key: "k2", kind: "clip", month: MONTH, step_id: "crash2", est_azn: 1 });
    await gw.submitting(db(), r.op_id, -1);
    const rec = await gw.recover(db());
    expect(rec.reconcile).toBe(1);
    const again = await gw.begin(db(), cfg(), { idem_key: "k2", kind: "clip", month: MONTH, step_id: "crash2", est_azn: 1 });
    expect(again.action).toBe("needs_human");
    const row = await db().prepare("SELECT state FROM ledger WHERE op_id=?").bind(r.op_id).first<{ state: string }>();
    expect(row?.state).toBe("UNCERTAIN"); // still counted against the budget
    expect(await usage(db(), "AZN", "step_id=?", ["crash2"])).toBe(1);
  });

  it("with a provider id: next runner polls instead of re-sending", async () => {
    await planStep("crash3", "AZN", 5);
    const r = await gw.begin(db(), cfg(), { idem_key: "k3", kind: "clip", month: MONTH, step_id: "crash3", est_azn: 1 });
    await gw.submitting(db(), r.op_id); await gw.submitted(db(), r.op_id, "fal-123");
    const again = await gw.begin(db(), cfg(), { idem_key: "k3", kind: "clip", month: MONTH, step_id: "crash3", est_azn: 1 });
    expect(again).toMatchObject({ action: "poll", provider_request_id: "fal-123" });
  });
});

describe("6. approvals", () => {
  it("one-time op approval passes soft limits once, never the hard limit; everything audited", async () => {
    await planStep("ap", "AZN", 1); // limit 1.3
    const q = { idem_key: "ap/1", kind: "clip", month: MONTH, step_id: "ap", est_azn: 2 };
    const p = await gw.begin(db(), cfg(), q);
    expect(p.action).toBe("paused");
    if (p.action !== "paused") return;
    expect((await decide(db(), { token: p.approval_token, action: "allow_op", actor: "owner" })).ok).toBe(true);
    expect((await gw.begin(db(), cfg(), q)).action).toBe("run");
    const q2 = { ...q, idem_key: "ap/2" };
    expect((await gw.begin(db(), cfg(), q2)).action).toBe("paused"); // approval did not lift future limits
    const audit = await db().prepare("SELECT COUNT(*) n FROM audit_log WHERE action='approval:allow_op'").first<{ n: number }>();
    expect(audit?.n).toBe(1);
  });

  it("raise_scope adds budget to that scope only", async () => {
    await planStep("rs", "AZN", 1);
    const p = await gw.begin(db(), cfg(), { idem_key: "rs/1", kind: "clip", month: MONTH, step_id: "rs", est_azn: 2 });
    if (p.action !== "paused") throw new Error("expected pause");
    await decide(db(), { token: p.approval_token, action: "raise_scope", amount: 1, actor: "owner" });
    expect((await gw.begin(db(), cfg(), { idem_key: "rs/1", kind: "clip", month: MONTH, step_id: "rs", est_azn: 2 })).action).toBe("run");
  });

  it("hard-limit violations cannot be approved", async () => {
    await planStep("hl", "CREDIT", 100000);
    const p = await gw.begin(db(), cfg(), { idem_key: "hl/1", kind: "clip", month: MONTH, step_id: "hl", est_credits: 20000 });
    if (p.action !== "paused") throw new Error("expected pause");
    expect(await decide(db(), { token: p.approval_token, action: "allow_op", actor: "owner" })).toMatchObject({ ok: false, reason: "hard_limit" });
  });
});

describe("downstream invalidation", () => {
  it("only dependents of a changed asset become STALE", async () => {
    await env.DB.batch([
      env.DB.prepare("INSERT INTO assets (id, sha256, r2_key, kind, status) VALUES ('ref','h1','k1','sheet','APPROVED'),('f1','h2','k2','frame','APPROVED'),('c1','h3','k3','clip','APPROVED'),('other','h4','k4','frame','APPROVED')"),
      env.DB.prepare("INSERT INTO asset_deps VALUES ('f1','ref'),('c1','f1')"),
    ]);
    expect((await gw.invalidateDownstream(env.DB, "ref")).sort()).toEqual(["c1", "f1"]);
    const other = await env.DB.prepare("SELECT status FROM assets WHERE id='other'").first<{ status: string }>();
    expect(other?.status).toBe("APPROVED");
  });
});
