// End-to-end dry run of the control plane (R-310..R-312) on the real D1 engine, Telegram mocked/offline.
// Episode → brief → script → scene plan → budget approval → package → manual footage receipt → QC flags →
// selective correction → approval → (assembly/crop/metadata run in the runner dry run) → private publish job.
// Every failure scenario of R-311 is exercised. Nothing here is production-ready proof of live integrations.
import { describe, expect, it } from "vitest";
import { env, SELF } from "cloudflare:test";
import { loadRegen } from "../src/regen/config";
import * as chars from "../src/regen/characters";
import * as ver from "../src/regen/versions";
import * as corr from "../src/regen/corrections";
import * as gw from "../src/gateway";
import * as prod from "../src/control/production";
import { receiveClip, recordCredits, reservePackage } from "../src/control/intake";
import * as pub from "../src/control/publish";
import { renderStatus } from "../src/control/status";
import { cfg, db } from "./helpers";

const month = new Date().toISOString().slice(0, 7);
const uid = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
let upd = 900000;
const hook = (u: any) => SELF.fetch("https://w/telegram/webhook", { method: "POST", body: JSON.stringify({ update_id: ++upd, ...u }), headers: { "X-Telegram-Bot-Api-Secret-Token": "tg-secret" } });
const lastMsg = async () => (await db().prepare("SELECT payload_json FROM tg_outbox WHERE method='sendMessage' ORDER BY id DESC LIMIT 1").first<any>()).payload_json;

async function episode() {
  const P = `EP${uid()}`;
  await db().prepare("INSERT OR IGNORE INTO series (id, name) VALUES ('akif-usta', 'Akif Usta')").run();
  await chars.syncPermanent(db(), "akif-usta", [
    { code: "AKIF_USTA", display_name: "Akif Usta", aliases: ["akif"], canon_status: "APPROVED", identity: { height_cm: 167 }, voice_ref_status: "APPROVED", voice_ref_asset_ids: [] },
    { code: "SEYMUR", display_name: "Seymur", aliases: ["seymur"], canon_status: "APPROVED", identity: { height_cm: 179 }, voice_ref_status: "APPROVED", voice_ref_asset_ids: [] },
  ]);
  const steps = ["Brief", "Ssenari", "Səhnə planı", "Büdcə təsdiqi", "Generasiya paketi", "Generasiya (Higgsfield, manual)", "Keyfiyyət yoxlaması", "Montaj", "Adaptive Crop", "Metadata", "Publish (private)"];
  await db().batch([
    db().prepare("INSERT INTO productions (id, series_id, kind, title, target_sec, state) VALUES (?, 'akif-usta', 'short', 'Dry run', 80, 'RUNNING')").bind(P),
    ...steps.map((s, i) => db().prepare("INSERT INTO steps (id, production_id, name, ord, state, needs_human) VALUES (?, ?, ?, ?, ?, ?)")
      .bind(`${P}:s${i}`, P, s, i, i < 3 ? "DONE" : "PENDING", [3, 5].includes(i) ? 1 : 0)),
    ...[1, 2, 3].map(i => db().prepare("INSERT INTO scenes (id, production_id, idx, shot_plan_json) VALUES (?, ?, ?, ?)").bind(`${P}_SC0${i}`, P, i, JSON.stringify({ duration_s: 10 }))),
    db().prepare("INSERT INTO budgets (unit, scope_type, scope_id, planned, ratio) VALUES ('CREDIT', 'step', ?, 30, 1.3)").bind(`${P}:generation`),
  ]);
  return P;
}

describe("end-to-end dry run (mock providers, no money)", () => {
  it("happy path: plan → approved package budget → clip → credits → correction → approve → private publish", async () => {
    const P = await episode();
    // budget approval for the three packages (10 credits each, observed price)
    for (const i of [1, 2, 3]) expect((await reservePackage(db(), cfg(), { production_id: P, scene_id: `${P}_SC0${i}`, credits: 10, month })).action).toBe("run");
    // manual footage receipt + actual credits
    for (const i of [1, 2, 3]) {
      const r = await receiveClip(db(), { production_id: P, scene_id: `${P}_SC0${i}`, file: { file_id: `F${P}${i}`, file_unique_id: `U${P}${i}`, file_size: 7_000_000, duration: 10, width: 1280, height: 720 }, expected_s: 10 });
      expect(r.warnings).toEqual([]);
      expect((await recordCredits(db(), cfg(), r.receipt.id, 10, "paid", month)).flags).toEqual([]);
      await db().prepare("INSERT INTO assets (id, sha256, r2_key, kind, status, tg_file_id) VALUES (?, ?, 'k', 'video', 'DRAFT', ?)").bind(`v${P}${i}`, `s${P}${i}`, `F${P}${i}`).run();
      await db().prepare("INSERT INTO assets (id, sha256, r2_key, kind, status) VALUES (?, ?, 'k', 'audio', 'DRAFT')").bind(`a${P}${i}`, `sa${P}${i}`).run();
      await ver.createVersion(db(), { scene_id: `${P}_SC0${i}`, production_id: P, video_asset_id: `v${P}${i}`, audio_asset_id: `a${P}${i}`, duration_ms: 10000, credits: 10,
        tracks: [{ track: "mixed", asset_id: `a${P}${i}` }],
        segments: [{ idx: 0, character_id: "AKIF_USTA", start_ms: 0, end_ms: 4500, text: "x" }, { idx: 1, character_id: "SEYMUR", start_ms: 5000, end_ms: 9000, text: "y" }] } as any);
    }
    // selective correction: owner recording replaces Seymur's line in SC02, free, video untouched
    const v2 = (await ver.activeVersion(db(), `${P}_SC02`)).id;
    const c = await corr.requestCorrection(db(), cfg(), loadRegen(env.REGEN_JSON), { version_id: v2, kind: "DELIVERY", character_id: "SEYMUR", params: { upload: true, method: "replace_segment_upload" }, month, actor: "owner" });
    expect(c.correction.state).toBe("READY");
    expect(c.plan.requires_paid).toBe(false);
    const claim: any = await corr.claimCorrection(db(), c.correction.id);
    const done = await corr.completeCorrection(db(), c.correction.id, { label: "seymur take", audio_asset_id: `a${P}2`, segments: claim.segments });
    for (const i of [1, 3]) expect((await ver.approveVersion(db(), (await ver.activeVersion(db(), `${P}_SC0${i}`)).id, "owner")).ok).toBe(true);
    expect((await ver.approveVersion(db(), done.version_id, "owner")).ok).toBe(true);
    const st = await renderStatus(db(), cfg(), P, month);
    expect(st.text).toContain("Səhnələr: 3/3 təsdiqlənib");
    expect(st.text).toMatch(/plan 30 · faktiki 30/);
    // private publish job (mock upload happens in the runner)
    const j = await pub.createJob(db(), { production_id: P, platform: "youtube", format: "short", file_sha256: "b".repeat(64) });
    await pub.claimJob(db(), j.job.id);
    expect((await pub.finishJob(db(), j.job.id, { ok: true, external_id: "mock" })).state).toBe("WAITING_FOR_MANUAL_PUBLICATION");
  });

  it("failure scenarios (R-311)", async () => {
    const P = await episode();
    const R = loadRegen(env.REGEN_JSON);
    await db().prepare("INSERT INTO assets (id, sha256, r2_key, kind, status) VALUES (?, ?, 'k', 'video', 'DRAFT')").bind(`v${P}`, `s${P}`).run();
    const v = await ver.createVersion(db(), { scene_id: `${P}_SC01`, production_id: P, video_asset_id: `v${P}`, audio_asset_id: null, duration_ms: 10000,
      segments: [{ idx: 0, character_id: "SEYMUR", start_ms: 0, end_ms: 4000, text: "y" }] } as any);

    // 1 missing voice reference file: synthetic voice is never offered
    const voice = await corr.requestCorrection(db(), cfg(), R, { version_id: v, kind: "VOICE", character_id: "SEYMUR", month, actor: "owner" });
    expect(voice.correction.state).toBe("BLOCKED");
    // 2 missing source audio (version without audio asset)
    const vol = await corr.requestCorrection(db(), cfg(), R, { version_id: v, kind: "VOLUME", params: { gain_db: 3 }, month, actor: "owner" });
    expect(vol.correction.block_reason).toBe("source_audio_unavailable");
    // 3 invalid Telegram callback
    await hook({ callback_query: { id: "x", data: "t:doesnotexist", message: { chat: { id: 777 } } } });
    expect(await lastMsg()).toContain("vaxtı keçib");
    // 4 duplicate approval: second decision on the same approval is refused
    await db().prepare("INSERT INTO approvals (token, kind, op_id, unit, state, details_json) VALUES (?, 'budget', 'o', 'CREDIT', 'PENDING', ?)").bind(`a${P}`, JSON.stringify({ violations: [{ hard: false }] })).run();
    const { decide } = await import("../src/approvals");
    expect((await decide(db(), { token: `a${P}`, action: "allow_op", actor: "owner" })).ok).toBe(true);
    expect((await decide(db(), { token: `a${P}`, action: "allow_op", actor: "owner" })).ok).toBe(false);
    // 5 failed generation: credits recorded as failed spend, clip rejected, nothing retried automatically
    const bad = await receiveClip(db(), { production_id: P, scene_id: `${P}_SC02`, file: { file_id: "Fb", file_unique_id: `Ub${P}`, duration: 10, width: 1280, height: 720 } });
    await reservePackage(db(), cfg(), { production_id: P, scene_id: `${P}_SC02`, credits: 10, month });
    const fr = await recordCredits(db(), cfg(), bad.receipt.id, 10, "failed_paid", month);
    expect(fr.ok).toBe(true);
    expect(await db().prepare("SELECT state FROM footage_receipts WHERE id=?").bind(bad.receipt.id).first<string>("state")).toBe("REJECTED");
    // 6 interrupted workflow: a paid op stuck in SUBMITTING goes to reconciliation, never re-sent
    const op = await gw.begin(db(), cfg(), { idem_key: `gen:${P}`, kind: "x", month, production_id: P, step_id: `${P}:generation`, est_credits: 5, lease_sec: 1 });
    expect(op.action).toBe("run");
    await gw.submitting(db(), op.op_id, -1);
    expect((await gw.begin(db(), cfg(), { idem_key: `gen:${P}`, kind: "x", month, production_id: P, step_id: `${P}:generation`, est_credits: 5 })).action).toBe("needs_human");
    // 7 budget exceeded: step plan 30 × 1.3 = 39 → a 30-credit package now pauses for approval
    const big = await reservePackage(db(), cfg(), { production_id: P, scene_id: `${P}_SC03`, credits: 30, month });
    expect(big.action).toBe("paused");
    // 8 unexpected credit consumption pauses the production
    const r3 = await receiveClip(db(), { production_id: P, scene_id: `${P}_SC01`, file: { file_id: "F3", file_unique_id: `U3${P}`, duration: 10, width: 1280, height: 720 } });
    await reservePackage(db(), cfg(), { production_id: P, scene_id: `${P}_SC01`, credits: 2, month, attempt: 2 });
    expect((await recordCredits(db(), cfg(), r3.receipt.id, 9, "paid", month)).flags).toContain("unexpected_credit_consumption");
    expect(await db().prepare("SELECT state FROM productions WHERE id=?").bind(P).first<string>("state")).toBe("PAUSED_BUDGET_APPROVAL");
    // 9 invalid media duration
    const r4 = await receiveClip(db(), { production_id: P, scene_id: `${P}_SC03`, file: { file_id: "F4", file_unique_id: `U4${P}`, duration: 3.2, width: 1280, height: 720 }, expected_s: 10 });
    expect(r4.warnings).toContain("invalid_duration");
    // 10 identity mismatch flag: never fixed automatically; regeneration is offered with its cost, owner decides
    const idc = await corr.requestCorrection(db(), cfg(), R, { version_id: v, kind: "IDENTITY", character_id: "SEYMUR", month, actor: "owner" });
    expect(idc.correction.state).not.toBe("READY");
    expect(idc.plan.options.some(o => o.method === "shot_regen")).toBe(true);
    expect(idc.plan.requires_paid || idc.correction.state === "BLOCKED").toBe(true);
    //     and replacing a permanent character's VOICE identity needs explicit authorization
    const vid = await corr.requestCorrection(db(), cfg(), R, { version_id: v, kind: "VOICE", character_id: "SEYMUR", params: { identity_change: true }, month, actor: "owner" });
    expect(vid.plan.notes).toContain("permanent_identity_needs_authorization");
    // 11 failed audio replacement: recorded as BLOCKED with reason, no automatic retry
    const up = await corr.requestCorrection(db(), cfg(), R, { version_id: v, kind: "DELIVERY", character_id: "SEYMUR", params: { upload: true, method: "replace_segment_upload" }, month, actor: "owner" });
    if (up.correction.state === "READY") {
      await corr.claimCorrection(db(), up.correction.id);
      await corr.failCorrection(db(), up.correction.id, "timing_mismatch", true);
      expect((await corr.getCorrection(db(), up.correction.id)).state).toBe("BLOCKED");
    } else {
      expect(up.correction.block_reason).toBe("source_audio_unavailable");
    }
    // 12 failed upload, then recovery of the same job
    const j = await pub.createJob(db(), { production_id: P, platform: "youtube", format: "long", file_sha256: "c".repeat(64) });
    await pub.claimJob(db(), j.job.id);
    await pub.saveSession(db(), j.job.id, "s1");
    expect((await pub.finishJob(db(), j.job.id, { ok: false, error: "ConnectionError" })).state).toBe("PUBLISH_FAILED");
    const again = await pub.claimJob(db(), j.job.id);
    expect(again.ok && again.job.upload_session === "s1").toBe(true);
    // 13 resume after restart: state lives in D1; the owner resumes once the pending approval is answered
    expect((await prod.resumeProduction(db(), P)).reason).toBe("budget_approval_pending");
    await db().prepare("UPDATE approvals SET state='DECIDED' WHERE state='PENDING'").run();
    expect((await prod.resumeProduction(db(), P)).state).toBe("RUNNING");
    // money summary: failed spend is visible separately
    const st = await renderStatus(db(), cfg(), P, month);
    expect(st.text).toContain("uğursuz 10");
  });
});
