// Selective regeneration (R-160..R-199): the 10 mandatory scenarios on the Control Worker side
// (planning, versions, budget, idempotency, recovery). Media processing itself is tested in runner/tests.
import { describe, expect, it } from "vitest";
import { env } from "cloudflare:test";
import { loadRegen, type RegenConfig } from "../src/regen/config";
import * as ver from "../src/regen/versions";
import * as chars from "../src/regen/characters";
import * as corr from "../src/regen/corrections";
import * as gw from "../src/gateway";
import { usage } from "../src/budget";
import { db, cfg, MONTH } from "./helpers";

const regen = () => loadRegen(env.REGEN_JSON);
let seq = 0;

/** EP01_SCxx: 10 s, Akif 0-3 s, Seymur 3-6 s, customer 6-10 s, one mixed audio track (no stems). */
async function fixture(opts: { overlap?: boolean; noAudio?: boolean; stemFor?: string; seymurVoice?: "pending" | "approved_missing" | "approved_file" } = {}) {
  const u = `${Date.now().toString(36)}${seq++}`;
  const sv = opts.seymurVoice ?? "pending";
  if (sv === "approved_file") {
    await db().prepare("INSERT OR IGNORE INTO assets (id, sha256, r2_key, kind, status) VALUES ('voice_seymur', 'sha-voice-seymur', 'refs/seymur.mp3', 'audio', 'APPROVED')").run();
  }
  const scene = `EP01_SC${u}`;
  const prod = `EP01_${u}`;
  await chars.syncPermanent(db(), "akif-usta", [
    { code: "AKIF_USTA", display_name: "Akif Usta", aliases: ["akif", "акиф"], canon_status: "APPROVED", identity: { height_cm: 167 }, voice_ref_status: "PENDING" },
    { code: "SEYMUR", display_name: "Seymur", aliases: ["seymur", "сеймур"], canon_status: "APPROVED", identity: { height_cm: 179 },
      voice_ref_status: sv === "pending" ? "PENDING" : "APPROVED", voice_ref_asset_ids: sv === "approved_file" ? ["voice_seymur"] : [] },
  ]);
  const cust = await chars.createTemporary(db(), "akif-usta", { production_id: prod, code: "CUSTOMER_01", display_name: "Müştəri 01", aliases: ["müştəri", "customer", "клиент"],
    identity: { age: 45, gender: "male", look: `moustache ${u}`, voice: "low, calm" } });
  const video = `vid_${u}`, audio = `aud_${u}`;
  await db().batch([
    db().prepare("INSERT INTO assets (id, sha256, r2_key, kind, status) VALUES (?, ?, ?, 'video', 'APPROVED')").bind(video, `sha-v-${u}`, `media/${u}.mp4`),
    db().prepare("INSERT INTO assets (id, sha256, r2_key, kind, status) VALUES (?, ?, ?, 'audio', 'APPROVED')").bind(audio, `sha-a-${u}`, `media/${u}.m4a`),
  ]);
  const tracks = [{ track: "mixed", asset_id: audio }];
  if (opts.stemFor) tracks.push({ track: `dialogue:${opts.stemFor}`, asset_id: `stem_${u}` });
  const v1 = await ver.createVersion(db(), {
    scene_id: scene, production_id: prod, label: "Original generation", video_asset_id: video, audio_asset_id: opts.noAudio ? null : audio,
    duration_ms: 10000, provider: "higgsfield", model: "muse-video-2.0", params: { aspect: "9:16", refs: 3, audio_refs: 2 }, credits: 10, tracks,
    segments: [
      { idx: 0, character_id: "AKIF_USTA", start_ms: 0, end_ms: 3000, text: "line A" },
      { idx: 1, character_id: "SEYMUR", start_ms: opts.overlap ? 2500 : 3000, end_ms: 6000, text: "line S" },
      { idx: 2, character_id: cust.id, start_ms: 6000, end_ms: 10000, text: "line C" },
    ],
  });
  return { scene, prod, v1, video, audio, customer: cust.id };
}

const request = (q: Partial<corr.CorrectionRequest> & { kind: any }, rc: RegenConfig = regen()) =>
  corr.requestCorrection(db(), cfg(), rc, { month: MONTH, ...q } as corr.CorrectionRequest);

describe("1+3. replace Seymur's voice without touching video or other dialogue", () => {
  it("no audio provider: nothing paid is chosen, video regeneration is only offered", async () => {
    const f = await fixture();
    const r = await request({ version_id: f.v1, kind: "VOICE", character_id: "SEYMUR" });
    expect(r.correction.state).toBe("BLOCKED");
    expect(r.correction.block_reason).toBe("audio_provider_missing");
    expect(r.plan.chosen).toBeNull();
    const shot = r.plan.options.find(o => o.method === "shot_regen")!;
    expect(shot.fallback).toBe(true);
    expect(shot.est).toBe(10);                        // observed Higgsfield benchmark, 10 s
    expect(r.plan.notes).toContain("voice_reference_pending");
    expect(r.plan.notes).toContain("mixed_track_only");
  });

  it("owner recording: free, new version reuses the original video asset, other lines stay native", async () => {
    const f = await fixture();
    const r = await request({ version_id: f.v1, kind: "DELIVERY", character_id: "SEYMUR", params: { upload: true, method: "replace_segment_upload" } });
    expect(r.correction.state).toBe("READY");
    expect(r.plan.requires_paid).toBe(false);
    expect(r.plan.chosen!.preserves).toEqual(expect.arrayContaining(["video", "other_dialogue", "ambience", "sfx", "music"]));
    expect(r.plan.savings_credits).toBe(10);
    expect(JSON.parse(r.correction.segment_idx_json)).toEqual([1]);

    const claim: any = await corr.claimCorrection(db(), r.correction.id);
    expect(claim.action).toBe("run");
    const segs = claim.segments.map((s: any) => (s.idx === 1 ? { ...s, source: "replacement", audio_asset_id: "take_1" } : s));
    const done = await corr.completeCorrection(db(), r.correction.id, { label: "Seymur voice correction", audio_asset_id: "aud_new", segments: segs });
    const v2 = await ver.getVersion(db(), done.version_id!);
    expect(v2.id).toBe(`${f.scene}_V02`);
    expect(v2.video_asset_id).toBe(f.video);          // same video bytes, no copy
    expect(v2.parent_id).toBe(f.v1);
    expect(v2.credits).toBe(0);
    const after = await ver.segmentsOf(db(), v2.id);
    expect(after.map((s: any) => s.source)).toEqual(["native", "replacement", "native"]);
    // V01 untouched and still active until the owner approves V02
    expect((await ver.activeVersion(db(), f.scene)).id).toBe(f.v1);
    expect((await ver.segmentsOf(db(), f.v1)).every((s: any) => s.source === "native")).toBe(true);
    // completing twice does not create another version
    expect((await corr.completeCorrection(db(), r.correction.id, {})).existing).toBe(true);
  });
});

describe("2. temporary customer voice", () => {
  it("a temporary character's voice may change; a permanent identity change needs explicit authorization", async () => {
    const f = await fixture();
    const c = await request({ version_id: f.v1, kind: "VOICE", character_id: f.customer, params: { identity_change: true, upload: true, method: "replace_segment_upload" } });
    expect(c.correction.state).toBe("READY");
    expect(JSON.parse(c.correction.segment_idx_json)).toEqual([2]);

    const p = await request({ version_id: f.v1, kind: "VOICE", character_id: "SEYMUR", params: { identity_change: true, identity_authorized: true } });
    expect(p.correction.state).toBe("BLOCKED");                     // the request cannot authorise itself
    expect(p.correction.block_reason).toBe("permanent_identity_needs_authorization");
    const a = await corr.authorizeIdentity(db(), cfg(), regen(), p.correction.id, "owner", MONTH);
    expect(a.ok).toBe(true);
    expect(a.correction.block_reason).toBe("audio_provider_missing");  // authorised, but still nothing that can do it
    const log = await db().prepare("SELECT COUNT(*) AS n FROM audit_log WHERE action='character:identity_change_authorized'").first<{ n: number }>();
    expect(log!.n).toBe(1);
  });

  it("temporary characters are episode-scoped and reuse in another episode is reported", async () => {
    const id = { age: 30, look: "red jacket" };
    const a = await chars.createTemporary(db(), "akif-usta", { production_id: "EPX1", code: "CUSTOMER_01", display_name: "Müştəri", identity: id });
    const b = await chars.createTemporary(db(), "akif-usta", { production_id: "EPX2", code: "CUSTOMER_01", display_name: "Müştəri", identity: id });
    expect(a.id).not.toBe(b.id);
    expect(b.reused_in).toEqual(["EPX1"]);
    expect((await chars.setTemporaryRefs(db(), a.id, "voice", ["v1"])).ok).toBe(true);
    expect((await chars.setTemporaryRefs(db(), a.id, "voice", ["v2"])).ok).toBe(false);   // locked for the episode
  });

  it("promotion to permanent only through a one-time owner decision", async () => {
    const t = await chars.createTemporary(db(), "akif-usta", { production_id: "EPX3", code: "VISITOR_01", display_name: "Qonaq", identity: { age: 60 } });
    const token = await chars.requestPromotion(db(), t.id);
    expect(await chars.getCharacter(db(), "VISITOR_01")).toBeNull();
    const r = await chars.decidePromotion(db(), token, true, "owner");
    expect(r.permanent_id).toBe("VISITOR_01");
    expect((await chars.getCharacter(db(), "VISITOR_01")).canon_status).toBe("PROPOSED");
    expect((await chars.decidePromotion(db(), token, true, "owner")).ok).toBe(false);
  });
});

describe("4. restore a previous version", () => {
  it("moves the active pointer back, costs nothing, deletes nothing", async () => {
    const f = await fixture();
    const v2 = await ver.createVersion(db(), { scene_id: f.scene, parent_id: f.v1, label: "fix", audio_asset_id: f.audio });
    await ver.approveVersion(db(), v2, "owner");
    expect((await ver.activeVersion(db(), f.scene)).id).toBe(v2);
    const r = await ver.restoreVersion(db(), f.scene, null, "owner");
    expect(r).toMatchObject({ ok: true, version_id: f.v1, cost: 0 });
    expect((await ver.history(db(), f.scene)).map(h => [h.id, h.active])).toEqual([[f.v1, true], [v2, false]]);
    await expect(db().prepare("DELETE FROM scene_versions WHERE id=?").bind(v2).run()).rejects.toThrow();
    await expect(db().prepare("UPDATE scene_versions SET video_asset_id='x' WHERE id=?").bind(v2).run()).rejects.toThrow();
    await expect(db().prepare("UPDATE assets SET r2_key='x' WHERE id=?").bind(f.video).run()).rejects.toThrow();
    await expect(db().prepare("DELETE FROM assets WHERE id=?").bind(f.video).run()).rejects.toThrow();
  });

  it("refuses to restore a version whose media was purged", async () => {
    const f = await fixture();
    await db().prepare("INSERT INTO assets (id, sha256, r2_key, kind, status) VALUES ('gone_'||?, 'gone_'||?, 'x', 'audio', 'PURGED')").bind(f.scene, f.scene).run();
    const v2 = await ver.createVersion(db(), { scene_id: f.scene, parent_id: f.v1, audio_asset_id: `gone_${f.scene}` });
    expect((await ver.restoreVersion(db(), f.scene, v2, "owner")).reason).toBe("media_unavailable");
  });
});

describe("5. budget", () => {
  it("planner blocks a correction the remaining credits cannot pay", async () => {
    const f = await fixture();
    await db().prepare("INSERT INTO ledger (op_id, unit, month, state, reserved, actual) VALUES ('used','CREDIT',?, 'COMMITTED', 9995, 9995)").bind(MONTH).run();
    const r = await request({ version_id: f.v1, kind: "VISUAL" });
    expect(r.correction.state).toBe("BLOCKED");
    expect(r.correction.block_reason).toBe("budget_exceeded");
  });

  it("unknown price needs an explicit ceiling; a ceiling above the 300 AZN hard cap is still refused by the Gateway", async () => {
    const f = await fixture({ seymurVoice: "approved_file" });
    const rc = regen();
    rc.capabilities.higgsfield_audio_only = { status: "VERIFIED", paid: true, unit: "AZN", price: null };  // hypothetical: verified, price unknown
    const r = await request({ version_id: f.v1, kind: "EMOTION", character_id: "SEYMUR", params: { direction: "up" } }, rc);
    expect(r.correction.state).toBe("AWAITING_APPROVAL");
    expect(r.correction.price_status).toBe("UNKNOWN");
    expect((await corr.approveCorrection(db(), r.correction.id, "owner")).reason).toBe("ceiling_required");
    expect((await corr.approveCorrection(db(), r.correction.id, "owner", { max_azn: 400 })).ok).toBe(true);
    const b = await gw.begin(db(), cfg(), { idem_key: `corr:${r.correction.id}`, kind: "correction", month: MONTH, est_azn: 400 });
    expect(b.action).toBe("paused");
    expect((b as any).violations.some((v: any) => v.hard)).toBe(true);
  });
});

describe("voice references", () => {
  it("an approved voice reference whose file is not in storage is not used for synthesis", async () => {
    const rc = regen();
    rc.capabilities.audio_tts = { status: "VERIFIED", paid: true, unit: "AZN", price: 0.1 };   // hypothetical provider
    const missing = await fixture({ seymurVoice: "approved_missing" });
    const a = await request({ version_id: missing.v1, kind: "EMOTION", character_id: "SEYMUR" }, rc);
    expect(a.plan.options.find(o => o.method === "replace_segment_tts")!.reason).toBe("voice_reference_file_missing");
    expect(a.plan.notes).toContain("voice_reference_file_missing");
    const ok = await fixture({ seymurVoice: "approved_file" });
    const b = await request({ version_id: ok.v1, kind: "EMOTION", character_id: "SEYMUR" }, rc);
    expect(b.correction.state).toBe("AWAITING_APPROVAL");
    expect(b.correction.method).toBe("replace_segment_tts");
    expect(b.correction.est_azn).toBe(0.1);
  });
});

describe("approval protects media", () => {
  it("approving a version makes its video/audio assets APPROVED (immutable)", async () => {
    const f = await fixture();
    await db().prepare("INSERT INTO assets (id, sha256, r2_key, kind, status) VALUES (?, ?, 'k', 'audio', 'DRAFT')").bind(`new_${f.scene}`, `sha_new_${f.scene}`).run();
    const v2 = await ver.createVersion(db(), { scene_id: f.scene, parent_id: f.v1, audio_asset_id: `new_${f.scene}` });
    await ver.approveVersion(db(), v2, "owner");
    const a = await db().prepare("SELECT status FROM assets WHERE id=?").bind(`new_${f.scene}`).first<{ status: string }>();
    expect(a!.status).toBe("APPROVED");
    await expect(db().prepare("DELETE FROM assets WHERE id=?").bind(`new_${f.scene}`).run()).rejects.toThrow();
  });
  it("lip-sync shift and SFX need an explicit amount / file before anything runs", async () => {
    const f = await fixture();
    const l = await request({ version_id: f.v1, kind: "LIPSYNC", character_id: "SEYMUR" });
    expect(l.correction.state).toBe("BLOCKED");
    const l2 = await request({ version_id: f.v1, kind: "LIPSYNC", character_id: "SEYMUR", params: { shift_ms: -80 } });
    expect(l2.correction.state).toBe("READY");
    expect((await request({ version_id: f.v1, kind: "SFX" })).correction.block_reason).toBe("needs_sfx_file");
  });
});

describe("6. missing audio-generation provider", () => {
  it("every voice-type correction reports the missing provider instead of guessing", async () => {
    const f = await fixture();
    for (const kind of ["PRONUNCIATION", "EMOTION", "DELIVERY"] as const) {
      const r = await request({ version_id: f.v1, kind, character_id: "AKIF_USTA", params: { k: kind } });
      expect(r.correction.block_reason).toBe("audio_provider_missing");
      expect(r.plan.options.find(o => o.method === "replace_segment_tts")!.reason).toBe("provider_missing");
    }
  });
  it("a small speed change is done locally for free", async () => {
    const f = await fixture();
    const r = await request({ version_id: f.v1, kind: "SPEED", character_id: "AKIF_USTA", params: { tempo: 1.05 } });
    expect(r.correction.state).toBe("READY");
    expect(r.correction.method).toBe("segment_tempo");
    const big = await request({ version_id: f.v1, kind: "SPEED", character_id: "AKIF_USTA", params: { tempo: 1.3 } });
    expect(big.correction.state).toBe("BLOCKED");
  });
});

describe("7. overlapping dialogue", () => {
  it("blocks local replacement when lines overlap and there is no separate stem", async () => {
    const f = await fixture({ overlap: true });
    const r = await request({ version_id: f.v1, kind: "DELIVERY", character_id: "SEYMUR", params: { upload: true } });
    expect(r.correction.state).toBe("BLOCKED");
    expect(r.correction.block_reason).toBe("overlapping_dialogue");
    expect(r.plan.options.filter(o => o.feasible).map(o => o.method)).toEqual(["shot_regen", "full_regen"]);
  });
  it("allows it when the character has an isolated dialogue stem", async () => {
    const f = await fixture({ overlap: true, stemFor: "SEYMUR" });
    const r = await request({ version_id: f.v1, kind: "DELIVERY", character_id: "SEYMUR", params: { upload: true } });
    expect(r.correction.state).toBe("READY");
    expect(r.plan.chosen!.quality_risk).toBeUndefined();
  });
});

describe("8. unavailable source audio", () => {
  it("never pretends to edit audio that does not exist", async () => {
    const f = await fixture({ noAudio: true });
    const r = await request({ version_id: f.v1, kind: "DELIVERY", character_id: "SEYMUR", params: { upload: true } });
    expect(r.correction.block_reason).toBe("source_audio_unavailable");
    const v = await request({ version_id: f.v1, kind: "VOLUME", params: { gain_db: 3 } });
    expect(v.correction.block_reason).toBe("source_audio_unavailable");
  });
});

describe("9. no duplicate paid requests", () => {
  it("same ask twice returns the open correction; its paid op runs once", async () => {
    const f = await fixture();
    const a = await request({ version_id: f.v1, kind: "VISUAL" });
    const b = await request({ version_id: f.v1, kind: "VISUAL" });
    expect(b.deduplicated).toBe(true);
    expect(b.correction.id).toBe(a.correction.id);
    expect(a.correction.state).toBe("AWAITING_APPROVAL");
    expect(a.correction.est_credits).toBe(10);

    // without approval the Gateway pauses (paid work needs the owner)
    const key = `corr:${a.correction.id}`;
    await corr.approveCorrection(db(), a.correction.id, "owner");
    const q = { idem_key: key, kind: "correction", month: MONTH, scene_id: f.scene, est_credits: 10 };
    const [x, y] = await Promise.all([gw.begin(db(), cfg(), q), gw.begin(db(), cfg(), q)]);
    expect([x.action, y.action].sort()).toEqual(["run", "wait"]);
    const op = x.action === "run" ? x.op_id : y.op_id;
    expect(op).toBe(a.correction.op_id);
    await gw.submitting(db(), op); await gw.submitted(db(), op, "manual-1");
    await gw.succeed(db(), op, "asset-new", { CREDIT: 10 });
    expect((await gw.begin(db(), cfg(), q)).action).toBe("cached");
    expect(await usage(db(), "CREDIT", "scene_id=?", [f.scene])).toBe(10);
  });
});

describe("10. interrupted correction jobs", () => {
  it("free job: back to READY; paid job with uncertain request: NEEDS_RECONCILIATION, never re-sent", async () => {
    const f = await fixture();
    const free = await request({ version_id: f.v1, kind: "NOISE" });
    await corr.claimCorrection(db(), free.correction.id);
    expect((await corr.claimCorrection(db(), free.correction.id) as any).action).toBe("wait");

    const paid = await request({ version_id: f.v1, kind: "CAMERA" });
    await corr.approveCorrection(db(), paid.correction.id, "owner");
    await corr.claimCorrection(db(), paid.correction.id);
    const b = await gw.begin(db(), cfg(), { idem_key: `corr:${paid.correction.id}`, kind: "correction", month: MONTH, est_credits: 10 });
    expect(b.action).toBe("run");
    await gw.submitting(db(), b.op_id);
    // runner dies: leases expire
    await db().prepare("UPDATE corrections SET lease_until=0").run();
    await db().prepare("UPDATE operations SET lease_until=0").run();
    await gw.recover(db());
    expect(await corr.recoverCorrections(db())).toEqual({ ready: 1, reconcile: 1 });
    expect((await corr.getCorrection(db(), free.correction.id)).state).toBe("READY");
    expect((await corr.getCorrection(db(), paid.correction.id)).state).toBe("NEEDS_RECONCILIATION");
    expect((await gw.begin(db(), cfg(), { idem_key: `corr:${paid.correction.id}`, kind: "correction", month: MONTH, est_credits: 10 })).action).toBe("needs_human");
  });
});
