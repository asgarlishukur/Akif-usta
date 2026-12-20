// Telegram Control Center (R-240..R-244), clip intake + credits (R-241, R-280), production control, publishing jobs.
import { afterEach, describe, expect, it, vi } from "vitest";
import { env, SELF } from "cloudflare:test";
import * as chars from "../src/regen/characters";
import * as ver from "../src/regen/versions";
import { sendSceneCard, sendBudgetCard } from "../src/telegram/bot";
import { renderStatus, syncStatus } from "../src/control/status";
import * as prod from "../src/control/production";
import { reservePackage } from "../src/control/intake";
import * as pub from "../src/control/publish";
import { cfg, db, MONTH } from "./helpers";

const uid = () => `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
const outbox = async () => (await db().prepare("SELECT method, payload_json FROM tg_outbox ORDER BY id").all<any>()).results.map(r => ({ method: r.method, ...JSON.parse(r.payload_json) }));
const lastMsg = async () => (await outbox()).filter(m => m.method === "sendMessage").at(-1);
const buttons = (m: any): { text: string; callback_data: string }[] => (m?.reply_markup?.inline_keyboard ?? []).flat();
let upd = 1000;
const hook = (u: any) => SELF.fetch("https://w/telegram/webhook", { method: "POST", body: JSON.stringify({ update_id: ++upd, ...u }), headers: { "X-Telegram-Bot-Api-Secret-Token": "tg-secret" } });
const press = (data: string) => hook({ callback_query: { id: "cq", data, message: { chat: { id: 777 } } } });
const btnOf = async (label: string) => buttons(await lastMsg()).find(b => b.text.includes(label))!;
const month = new Date().toISOString().slice(0, 7);

async function production(n = 3) {
  const p = `EP${uid()}`;
  await db().prepare("INSERT OR IGNORE INTO series (id, name) VALUES ('akif-usta', 'Akif Usta')").run();
  await db().prepare("INSERT INTO productions (id, series_id, kind, title, target_sec, state) VALUES (?, 'akif-usta', 'short', 'Üç gün', 80, 'RUNNING')").bind(p).run();
  for (let i = 1; i <= n; i++) {
    await db().prepare("INSERT INTO scenes (id, production_id, idx, shot_plan_json) VALUES (?, ?, ?, ?)").bind(`${p}_SC0${i}`, p, i, JSON.stringify({ duration_s: 10 })).run();
  }
  await db().batch([
    db().prepare("INSERT INTO steps (id, production_id, name, ord, state) VALUES (?, ?, 'Ssenari', 1, 'DONE')").bind(`${p}:script`, p),
    db().prepare("INSERT INTO steps (id, production_id, name, ord, state, needs_human) VALUES (?, ?, 'Generasiya (Higgsfield, manual)', 2, 'PENDING', 1)").bind(`${p}:generation`, p),
    // planned credit budget of the generation step (a step without a plan needs approval, R-69)
    db().prepare("INSERT INTO budgets (unit, scope_type, scope_id, planned, ratio) VALUES ('CREDIT', 'step', ?, 30, 1.3)").bind(`${p}:generation`),
  ]);
  return p;
}

async function versionIn(p: string, sceneNo = 1) {
  await chars.syncPermanent(db(), "akif-usta", [{ code: "AKIF_USTA", display_name: "Akif Usta", aliases: ["akif"], canon_status: "APPROVED", identity: {} }]);
  const u = uid();
  await db().prepare("INSERT INTO assets (id, sha256, r2_key, kind, status) VALUES (?, ?, 'k', 'video', 'DRAFT')").bind(`v${u}`, `s${u}`).run();
  return ver.createVersion(db(), { scene_id: `${p}_SC0${sceneNo}`, production_id: p, video_asset_id: `v${u}`, audio_asset_id: null, duration_ms: 10000, credits: 10,
    segments: [{ idx: 0, character_id: "AKIF_USTA", start_ms: 0, end_ms: 4000, text: "a" }] } as any);
}

afterEach(() => vi.restoreAllMocks());

describe("buttons: stale state and one press only", () => {
  it("an old card stops working as soon as the scene changes, and a fresh card is sent", async () => {
    const p = await production();
    const v1 = await versionIn(p);
    await sendSceneCard(env as any, v1);
    const oldVoice = await btnOf("Səsi dəyiş");
    await ver.createVersion(db(), { scene_id: `${p}_SC01`, parent_id: v1, audio_asset_id: null });   // new version = new state
    await press(oldVoice.callback_data);
    const msgs = (await outbox()).filter(m => m.method === "sendMessage");
    expect(msgs.at(-2).text).toContain("Bu kart köhnəlib");
    expect(msgs.at(-1).text).toContain(`${p}_SC01_V`);                // fresh scene card
    expect(await db().prepare("SELECT COUNT(*) AS n FROM corrections").first<number>("n")).toBe(0);
  });

  it("double tap on approve acts once; Telegram resending the same update is ignored", async () => {
    const p = await production();
    const v = await versionIn(p);
    await sendSceneCard(env as any, v);
    const ok = await btnOf("Təsdiq");
    await press(ok.callback_data);
    await press(ok.callback_data);
    const texts = (await outbox()).filter(m => m.method === "sendMessage").map(m => m.text);
    expect(texts.filter(t => t.includes("təsdiqləndi")).length).toBe(1);
    expect(texts.some(t => t.includes("artıq icra olunub") || t.includes("köhnəlib"))).toBe(true);
    const before = (await outbox()).length;
    const u = { update_id: 555000, message: { chat: { id: 777 }, text: "/scene x" } };
    await SELF.fetch("https://w/telegram/webhook", { method: "POST", body: JSON.stringify(u), headers: { "X-Telegram-Bot-Api-Secret-Token": "tg-secret" } });
    const mid = (await outbox()).length;
    await SELF.fetch("https://w/telegram/webhook", { method: "POST", body: JSON.stringify(u), headers: { "X-Telegram-Bot-Api-Secret-Token": "tg-secret" } });
    expect((await outbox()).length).toBe(mid);
    expect(mid).toBeGreaterThan(before);
  });
});

describe("pinned live status message", () => {
  it("shows episode, stage, scenes, plan vs actual, remaining budget and credits", async () => {
    const p = await production(3);
    const v = await versionIn(p, 1);
    await ver.approveVersion(db(), v, "owner");
    await reservePackage(db(), cfg(), { production_id: p, scene_id: `${p}_SC02`, credits: 10, month });
    const { text } = await renderStatus(db(), cfg(), p, month);
    expect(text).toContain(p);
    expect(text).toContain("Üç gün");
    expect(text).toContain("Generasiya (Higgsfield, manual)");
    expect(text).toContain("Səhnələr: 1/3 təsdiqlənib");
    expect(text).toMatch(/Kredit: plan 10 · faktiki 0 · rezerv 10/);
    expect(text).toContain("sərt limit 300");
    expect(text).toContain("(Bakı)");
  });

  it("first sync sends silently and pins (unpinning the older one), next syncs edit in place; Telegram down = dirty, no throw", async () => {
    const pOld = await production(1);
    const p = await production(2);
    const calls: any[] = [];
    let id = 50;
    vi.spyOn(globalThis, "fetch").mockImplementation(async (url: any, init: any) => {
      const method = String(url).split("/").pop();
      const body = JSON.parse(init.body);
      calls.push({ method, body });
      return new Response(JSON.stringify({ ok: true, result: method === "sendMessage" ? { message_id: ++id } : true }));
    });
    const e = { DB: env.DB, TELEGRAM_BOT_TOKEN: "x", OWNER_CHAT_ID: "777" };
    expect((await syncStatus(e, cfg(), pOld, month)).created).toBe(true);
    expect((await syncStatus(e, cfg(), p, month)).created).toBe(true);
    expect(calls.filter(c => c.method === "unpinChatMessage").length).toBe(1);
    expect(calls.filter(c => c.method === "pinChatMessage").every(c => c.body.disable_notification)).toBe(true);
    expect(calls.find(c => c.method === "sendMessage").body.disable_notification).toBe(true);
    expect((await syncStatus(e, cfg(), p, month)).unchanged).toBe(true);           // nothing changed: no call
    await prod.pauseProduction(db(), p);
    const n = calls.length;
    expect((await syncStatus(e, cfg(), p, month)).edited).toBe(true);
    expect(calls.slice(n).map(c => c.method)).toEqual(["editMessageText"]);
    vi.restoreAllMocks();
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new Error("network down"));
    await prod.resumeProduction(db(), p);
    expect((await syncStatus(e, cfg(), p, month)).ok).toBe(false);
    expect(await db().prepare("SELECT dirty FROM status_messages WHERE production_id=?").bind(p).first<number>("dirty")).toBe(1);
  });
});

describe("production control", () => {
  it("pause / resume / cancel from the status buttons; resume waits for a pending budget approval", async () => {
    const p = await production();
    await prod.pauseProduction(db(), p, "PAUSED_BUDGET_APPROVAL", "system");
    await db().prepare("INSERT INTO operations (op_id, idem_key, kind, production_id, month, state, est_credits) VALUES ('opx', 'kx', 'higgsfield_manual', ?, ?, 'PAUSED_CREDIT', 10)").bind(p, month).run();
    await db().prepare("INSERT INTO approvals (token, kind, op_id, unit, state, details_json) VALUES ('tk1', 'budget', 'opx', 'CREDIT', 'PENDING', '{}')").run();
    expect((await prod.resumeProduction(db(), p)).reason).toBe("budget_approval_pending");
    await db().prepare("UPDATE approvals SET state='DECIDED' WHERE token='tk1'").run();
    expect((await prod.resumeProduction(db(), p)).state).toBe("RUNNING");
    const c = await prod.cancelProduction(db(), p);
    expect(c.state).toBe("CANCELLED");
    expect(await db().prepare("SELECT state FROM operations WHERE op_id='opx'").first<string>("state")).toBe("CANCELLED");
  });

  it("retry never re-runs a paid request with unknown outcome or a failed paid op without approval", async () => {
    const p = await production();
    await db().prepare("INSERT INTO operations (op_id, idem_key, kind, production_id, month, state, est_credits) VALUES ('opu', 'ku', 'gen', ?, ?, 'NEEDS_RECONCILIATION', 10), ('opf', 'kf', 'gen', ?, ?, 'FAILED', 10)").bind(p, month, p, month).run();
    await db().prepare("UPDATE steps SET state='FAILED', op_id='opu' WHERE id=?").bind(`${p}:generation`).run();
    expect((await prod.retryStep(db(), p, null)).reason).toBe("paid_outcome_unknown");
    await db().prepare("UPDATE steps SET op_id='opf' WHERE id=?").bind(`${p}:generation`).run();
    expect((await prod.retryStep(db(), p, null)).reason).toBe("paid_retry_needs_approval");
    await db().prepare("UPDATE steps SET op_id=NULL WHERE id=?").bind(`${p}:generation`).run();
    expect((await prod.retryStep(db(), p, null)).ok).toBe(true);
    expect(await db().prepare("SELECT attempts FROM steps WHERE id=?").bind(`${p}:generation`).first<number>("attempts")).toBe(1);
  });
});

describe("Higgsfield clip intake and actual credits", () => {
  const clip = (u: string, extra: any = {}) => ({ file_id: `F${u}`, file_unique_id: `U${u}`, file_size: 8_000_000, duration: 10, width: 1280, height: 720, mime_type: "video/mp4", ...extra });

  it("clip with scene code: receipt, credit buttons, credits committed against the approved package; duplicates ignored", async () => {
    const p = await production();
    const r = await reservePackage(db(), cfg(), { production_id: p, scene_id: `${p}_SC01`, credits: 10, month });
    expect(r.action).toBe("run");
    const u = uid();
    await hook({ message: { chat: { id: 777 }, video: clip(u), caption: `${p}_SC01` } });
    expect((await lastMsg()).text).toContain("Qəbul edildi");
    await press((await btnOf("10 kredit")).callback_data);
    expect((await lastMsg()).text).toContain("Qeyd olundu: 10 kredit");
    const l = await db().prepare("SELECT state, reserved, actual, source FROM ledger WHERE unit='CREDIT' AND production_id=?").bind(p).all<any>();
    expect(l.results).toEqual([{ state: "COMMITTED", reserved: 10, actual: 10, source: "manual" }]);
    await hook({ message: { chat: { id: 777 }, video: clip(u), caption: `${p}_SC01` } });
    expect((await lastMsg()).text).toContain("artıq qəbul olunub");
    expect(await db().prepare("SELECT COUNT(*) AS n FROM footage_receipts WHERE production_id=?").bind(p).first<number>("n")).toBe(1);
  });

  it("unexpected credit use is recorded truthfully and pauses the production; promo credits do not count", async () => {
    const p = await production();
    await reservePackage(db(), cfg(), { production_id: p, scene_id: `${p}_SC02`, credits: 10, month });
    await hook({ message: { chat: { id: 777 }, video: clip(uid()), caption: `${p}_SC02` } });
    await press((await btnOf("Başqa")).callback_data);
    await hook({ message: { chat: { id: 777 }, text: "25" } });
    const t = (await lastMsg()).text;
    expect(t).toContain("130%");
    expect(t).toContain("dayandırıldı");
    expect(await db().prepare("SELECT state FROM productions WHERE id=?").bind(p).first<string>("state")).toBe("PAUSED_BUDGET_APPROVAL");
    await hook({ message: { chat: { id: 777 }, video: clip(uid()), caption: `${p}_SC03` } });
    await press((await btnOf("Promo")).callback_data);
    const promo = await db().prepare("SELECT unit, actual FROM ledger WHERE production_id=? AND source='promo'").bind(p).first<any>();
    expect(promo.unit).toBe("PROMO_CREDIT");
  });

  it("too big for the bot, wrong duration and portrait clips are flagged with a fallback", async () => {
    const p = await production();
    await hook({ message: { chat: { id: 777 }, video: clip(uid(), { file_size: 60_000_000, duration: 4, width: 720, height: 1280 }), caption: `${p}_SC01` } });
    const t = (await lastMsg()).text;
    expect(t).toContain("20 MB");
    expect(t).toContain("Müddət");
    expect(t).toContain("16:9");
    expect(await db().prepare("SELECT state FROM footage_receipts WHERE production_id=?").bind(p).first<string>("state")).toBe("TOO_BIG_FOR_BOT");
  });

  it("a clip without a scene is not guessed", async () => {
    await hook({ message: { chat: { id: 777 }, video: clip(uid()) } });
    expect((await lastMsg()).text).toContain("hansı səhnə");
  });
});

describe("budget approval card", () => {
  it("soft limit: one-time approval; hard limit: no approve button at all", async () => {
    await db().prepare("INSERT INTO approvals (token, kind, op_id, unit, scope_type, scope_id, amount, details_json) VALUES ('soft1', 'budget', 'o1', 'AZN', 'step', 's', 1, ?), ('hard1', 'budget', 'o2', 'AZN', 'month_hard', 'm', 1, ?)")
      .bind(JSON.stringify({ kind: "test", violations: [{ scope: "step", used: 2, next: 1, limit: 2.6, hard: false }] }),
        JSON.stringify({ kind: "test", violations: [{ scope: "month_hard", used: 299, next: 2, limit: 300, hard: true }] })).run();
    await sendBudgetCard(env as any, "hard1");
    expect(buttons(await lastMsg()).map(b => b.text)).toEqual(["Başa düşdüm"]);
    expect((await lastMsg()).text).toContain("Sərt limit heç bir təsdiqlə keçilmir");
    await sendBudgetCard(env as any, "soft1");
    await press((await btnOf("Bir dəfə icazə")).callback_data);
    expect(await db().prepare("SELECT state FROM approvals WHERE token='soft1'").first<string>("state")).toBe("APPROVED");
  });
});

describe("publishing jobs (mock until YouTube is connected)", () => {
  it("private only, one job per file, resumable claim, private upload never reported as public", async () => {
    const sha = "a".repeat(64);
    await expect(pub.createJob(db(), { production_id: "P", platform: "youtube", format: "short", file_sha256: sha, privacy: "public" })).rejects.toThrow();
    const a = await pub.createJob(db(), { production_id: "P", platform: "youtube", format: "short", file_sha256: sha });
    const b = await pub.createJob(db(), { production_id: "P", platform: "youtube", format: "short", file_sha256: sha });
    expect(b.duplicate).toBe(true);
    expect((await pub.claimJob(db(), a.job.id)).ok).toBe(true);
    await pub.saveSession(db(), a.job.id, "session-1");
    const again = await pub.claimJob(db(), a.job.id);          // crash: the runner resumes the same session
    expect(again.job.upload_session).toBe("session-1");
    const f = await pub.finishJob(db(), a.job.id, { ok: true, external_id: "yt1" });
    expect(f.state).toBe("WAITING_FOR_MANUAL_PUBLICATION");
    expect((await pub.claimJob(db(), a.job.id)).ok).toBe(false);  // finished: never uploaded twice
  });
});
