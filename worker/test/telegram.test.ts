// Telegram correction interface: owner-only, scene card buttons, character menus, natural-language corrections.
import { describe, expect, it } from "vitest";
import { env, SELF } from "cloudflare:test";
import { parseIntent, type CharacterRef } from "../src/telegram/nlp";
import * as chars from "../src/regen/characters";
import * as ver from "../src/regen/versions";
import { sendSceneCard } from "../src/telegram/bot";
import { db } from "./helpers";

const C: CharacterRef[] = [
  { id: "AKIF_USTA", display_name: "Akif Usta", aliases: ["akif", "акиф", "usta"], scope: "PERMANENT" },
  { id: "SEYMUR", display_name: "Seymur", aliases: ["сеймур"], scope: "PERMANENT" },
  { id: "EP1:CUSTOMER_01", display_name: "Müştəri 01", aliases: ["müştəri", "customer", "клиент"], scope: "EPISODE" },
];

describe("natural-language corrections (az / en / ru)", () => {
  const cases: [string, string, string | null, Record<string, unknown>?][] = [
    ["Seymurun səsini dəyiş, görüntüyə toxunma.", "VOICE", "SEYMUR", { identity_change: false }],
    ["Akif bir az daha əsəbi danışsın.", "EMOTION", "AKIF_USTA", { emotion: "angry", direction: "up" }],
    ["Müştərinin səsi xoşuma gəlmədi, başqa səs seç.", "VOICE", "EP1:CUSTOMER_01", { identity_change: true }],
    ["Azərbaycan dilində daha təbii danışsın.", "DELIVERY", null],
    ["Sonuncu sözü düzgün tələffüz etsin.", "PRONUNCIATION", null, { target: "last_word" }],
    ["Sadəcə son 2 saniyəni qısalt.", "DURATION", null, { trim_end_ms: 2000 }],
    ["Əvvəlki versiyaya qayıt.", "RESTORE", null],
    ["Change the customer's voice, don't touch the video", "VOICE", "EP1:CUSTOMER_01"],
    ["Make Akif speak a bit faster", "SPEED", "AKIF_USTA", { tempo: 1.05 }],
    ["Поменяй голос Сеймура, видео не трогай", "VOICE", "SEYMUR"],
    ["Акиф должен говорить спокойнее, меньше эмоций", "EMOTION", "AKIF_USTA", { direction: "down" }],
    ["Губы не совпадают у клиента", "LIPSYNC", "EP1:CUSTOMER_01"],
    ["Fon küyünü təmizlə", "NOISE", null],
    ["верни предыдущую версию", "RESTORE", null],
  ];
  for (const [text, kind, ch, params] of cases) {
    it(text, () => {
      const it_ = parseIntent(text, C);
      expect(it_.kind).toBe(kind);
      expect(it_.character_id).toBe(ch);
      if (params) expect(it_.params).toMatchObject(params);
      if (["VOICE", "DELIVERY", "EMOTION", "SPEED", "PRONUNCIATION"].includes(kind)) expect(it_.keep_video).toBe(true);
    });
  }
  it("unknown text becomes a CUSTOM request, not a guess", () => {
    expect(parseIntent("hmm bilmirəm", C)).toMatchObject({ kind: "CUSTOM", confident: false });
  });
});

async function scene() {
  const u = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
  await chars.syncPermanent(db(), "akif-usta", [
    { code: "AKIF_USTA", display_name: "Akif Usta", aliases: ["akif"], canon_status: "APPROVED", identity: {} },
    { code: "SEYMUR", display_name: "Seymur", aliases: ["seymur"], canon_status: "APPROVED", identity: {} },
    { code: "SHUPCHELNIK", display_name: "Şupçelnik", aliases: ["pişik"], canon_status: "APPROVED", identity: {} },
  ]);
  await db().prepare("INSERT INTO assets (id, sha256, r2_key, kind, status) VALUES (?, ?, 'k', 'video', 'DRAFT'), (?, ?, 'k', 'audio', 'DRAFT')")
    .bind(`v${u}`, `sv${u}`, `a${u}`, `sa${u}`).run();
  return ver.createVersion(db(), { scene_id: `EP01_SC${u}`, video_asset_id: `v${u}`, audio_asset_id: `a${u}`, duration_ms: 10000, credits: 10,
    tracks: [{ track: "mixed", asset_id: `a${u}` }],
    segments: [{ idx: 0, character_id: "AKIF_USTA", start_ms: 0, end_ms: 4000, text: "a" }, { idx: 1, character_id: "SEYMUR", start_ms: 4000, end_ms: 8000, text: "b" }] });
}

const outbox = async () => (await db().prepare("SELECT method, payload_json FROM tg_outbox ORDER BY id").all<any>()).results.map(r => ({ method: r.method, ...JSON.parse(r.payload_json) }));
const lastMsg = async () => (await outbox()).filter(m => m.method === "sendMessage").at(-1);
const buttons = (m: any): { text: string; callback_data: string }[] => (m.reply_markup?.inline_keyboard ?? []).flat();

async function hook(update: unknown) {
  return SELF.fetch("https://w/telegram/webhook", { method: "POST", body: JSON.stringify(update), headers: { "X-Telegram-Bot-Api-Secret-Token": "tg-secret" } });
}
const press = (data: string) => hook({ callback_query: { id: "cq", data, message: { chat: { id: 777 } } } });
const say = (text: string) => hook({ message: { chat: { id: 777 }, text } });

describe("scene card and correction menus", () => {
  it("scene card has the 12 correction buttons (+ compare, clip upload, last approved) and the cost; Telegram being unreachable is not an error", async () => {
    const v = await scene();
    expect((await sendSceneCard(env as any, v)).ok).toBe(true);
    const m = await lastMsg();
    expect(m.text).toContain(v);
    expect(m.text).toContain("10 kredit");
    expect(buttons(m).map(b => b.text)).toEqual(["✅ Təsdiq", "🎙 Səsi dəyiş", "🗣 Tələffüz", "👄 Lip-sync", "🎭 Emosiya", "🔊 Səs", "🖼 Görüntü", "⏱ Vaxt",
      "🔄 Səhnəni yenidən", "✏️ Öz düzəlişim", "↩️ Əvvəlki versiya", "⏸ Pauza", "🔍 Əvvəl/Sonra", "📥 Klip yüklə", "↩️ Son təsdiqlənmiş"]);
    expect(buttons(m).every(b => b.callback_data.length <= 64)).toBe(true);
    expect((await db().prepare("SELECT COUNT(*) AS n FROM tg_outbox WHERE state='PENDING'").first<{ n: number }>())!.n).toBeGreaterThan(0); // no token in tests
  });

  it("Change Voice lists only the characters present in the scene, then the voice options", async () => {
    const v = await scene();
    await sendSceneCard(env as any, v);
    const voice = buttons(await lastMsg()).find(b => b.text.includes("Səsi dəyiş"))!;
    await press(voice.callback_data);
    const pick = await lastMsg();
    expect(buttons(pick).map(b => b.text)).toEqual(["Akif Usta", "Seymur", "Digər"]);   // no cat: not in this scene
    await press(buttons(pick)[1].callback_data);
    const opts = buttons(await lastMsg()).map(b => b.text);
    expect(opts).toContain("Kimlik qalsın, ifadəni yenidən et");
    expect(opts).toContain("🔐 Daimi səs kimliyini dəyiş (icazə tələb edir)");
    expect(opts).not.toContain("Bu müvəqqəti personajın səsini dəyiş");
    await press(buttons(await lastMsg()).find(b => b.text.startsWith("Kimlik"))!.callback_data);
    const card = await lastMsg();
    expect(card.text).toContain("Səhnənin indiki xərci: 10 kredit");
    expect(card.text).toContain("Tam yenidən generasiya: 10 kredit");
    expect(card.text).toContain("səs generasiyası xidməti qoşulmayıb");
    expect(buttons(card).map(b => b.text)).toContain("📤 Yazımı göndərəcəm");
  });

  it("free-text correction and upload of a replacement recording", async () => {
    const v = await scene();
    await sendSceneCard(env as any, v);
    await say("Seymurun səsini dəyiş, görüntüyə toxunma");
    const card = await lastMsg();
    await press(buttons(card).find(b => b.text.includes("Yazımı"))!.callback_data);
    await hook({ message: { chat: { id: 777 }, voice: { file_id: "F1", duration: 3, mime_type: "audio/ogg" } } });
    const c = await db().prepare("SELECT * FROM corrections WHERE state='READY'").first<any>();
    expect(c.method).toBe("replace_segment_upload");
    expect(JSON.parse(c.params_json).upload_file.telegram_file_id).toBe("F1");
    expect((await lastMsg()).text).toContain("növbəyə qoyuldu");
  });

  it("previous version and approve from Telegram", async () => {
    const v1 = await scene();
    const sc = (await ver.getVersion(db(), v1)).scene_id;
    const v2 = await ver.createVersion(db(), { scene_id: sc, parent_id: v1, audio_asset_id: null });
    await ver.approveVersion(db(), v2, "owner");
    await sendSceneCard(env as any, v2);
    await say("Əvvəlki versiyaya qayıt");
    expect((await lastMsg()).text).toContain(`Aktiv versiya: ${v1}`);
    expect((await ver.activeVersion(db(), sc)).id).toBe(v1);
  });

  it("ignores everyone except the owner", async () => {
    await scene();
    const before = (await outbox()).length;
    await hook({ message: { chat: { id: 123 }, text: "Əvvəlki versiyaya qayıt" } });
    expect((await outbox()).length).toBe(before);
  });
});
