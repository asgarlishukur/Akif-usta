// Telegram control plane for scene review and selective corrections (R-173..R-176).
// Only the owner's chat is served. Every reply goes through the outbox (a Telegram failure never stops work).
import { loadBudget } from "../config";
import { loadRegen } from "../regen/config";
import { approveVersion, getVersion, restoreVersion, sceneCost } from "../regen/versions";
import { charactersInVersion, getCharacter } from "../regen/characters";
import { approveCorrection, authorizeIdentity, cancelCorrection, getCorrection, requestCorrection } from "../regen/corrections";
import type { CorrectionKind, Plan } from "../regen/planner";
import { btn, correctionKeyboard, planText, sceneCardText, sceneKeyboard, VOICE_OPTIONS, type Keyboard } from "./cards";
import { deliver, type TgCall } from "./send";
import { parseIntent, type CharacterRef } from "./nlp";
import { decide } from "../approvals";
import * as prod from "../control/production";
import { syncStatus } from "../control/status";
import { receiveClip, recordCredits, TOO_BIG_HELP_AZ, type ClipFile, type CreditKind } from "../control/intake";
import { stateVer } from "./cards";

export interface BotEnv {
  DB: D1Database;
  BUDGET_JSON: string;
  REGEN_JSON: string;
  OWNER_CHAT_ID?: string;
  TELEGRAM_BOT_TOKEN?: string;
}

const month = () => new Date().toISOString().slice(0, 7);
const msg = (text: string, keyboard?: Keyboard): TgCall => ({ method: "sendMessage", payload: { text, ...(keyboard?.length ? { reply_markup: { inline_keyboard: keyboard } } : {}) } });

const KIND_AZ: Record<string, string> = {
  VOICE: "Səs", DELIVERY: "Danışıq ifadəsi", PRONUNCIATION: "Tələffüz", SPEED: "Danışıq sürəti", EMOTION: "Emosiya", VOLUME: "Səs səviyyəsi",
  NOISE: "Fon küyü", SFX: "Səs effekti", LIPSYNC: "Lip-sync", VISUAL: "Görüntü", IDENTITY: "Personajın görünüşü", CAMERA: "Kamera",
  DURATION: "Müddət", FULL_REGEN: "Tam səhnə", CUSTOM: "Xüsusi düzəliş",
};

async function getState(db: D1Database, chat: string) {
  const r = await db.prepare("SELECT state_json FROM tg_chat_state WHERE chat_id=?").bind(chat).first<{ state_json: string }>();
  return r ? JSON.parse(r.state_json) : {};
}
async function setState(db: D1Database, chat: string, s: Record<string, unknown>) {
  await db.prepare(`INSERT INTO tg_chat_state (chat_id, state_json) VALUES (?, ?) ON CONFLICT(chat_id) DO UPDATE SET state_json=excluded.state_json,
    updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')`).bind(chat, JSON.stringify(s)).run();
}

async function charRefs(db: D1Database, version_id: string): Promise<CharacterRef[]> {
  return (await charactersInVersion(db, version_id)).map((c: any) => ({ id: c.id, display_name: c.display_name, aliases: JSON.parse(c.aliases_json || "[]"), scope: c.scope }));
}

/** Sends the scene review card (called by the runner after a generation or a correction). */
export async function sendSceneCard(env: BotEnv, version_id: string, extra: { preview_url?: string | null } = {}) {
  if (!env.OWNER_CHAT_ID) return { ok: false, reason: "no_owner_chat" };
  const v = await getVersion(env.DB, version_id);
  if (!v) throw new Error("unknown version");
  const st = await getState(env.DB, env.OWNER_CHAT_ID);
  await setState(env.DB, env.OWNER_CHAT_ID, { ...st, v: version_id, await: null });
  await deliver(env, env.OWNER_CHAT_ID, [msg(sceneCardText(v, await sceneCost(env.DB, v.scene_id), extra), await sceneKeyboard(env.DB, version_id))]);
  return { ok: true };
}

async function correction(env: BotEnv, chat: string, q: { v: string; kind: CorrectionKind; c?: string | null; params?: Record<string, unknown>; instruction?: string }) {
  const r = await requestCorrection(env.DB, loadBudget(env.BUDGET_JSON), loadRegen(env.REGEN_JSON),
    { version_id: q.v, kind: q.kind, character_id: q.c ?? null, params: q.params, instruction: q.instruction ?? null, month: month(), actor: "owner" });
  return correctionReply(env, chat, r.correction, r.plan, r.deduplicated);
}

async function correctionReply(env: BotEnv, chat: string, c: any, p: Plan, dedup = false): Promise<TgCall[]> {
  const ch = c.character_id ? await getCharacter(env.DB, c.character_id) : null;
  const title = `${KIND_AZ[c.kind] ?? c.kind}${ch ? ` · ${ch.display_name}` : ""} · ${c.base_version_id}`;
  let text = planText(title, p);
  if (dedup) text = "ℹ️ Bu düzəliş artıq açıqdır, təkrar yaradılmadı.\n\n" + text;
  if (c.state === "READY") text += "\n\n▶️ Pulsuz düzəlişdir, növbəyə qoyuldu. Nəticə yeni versiya kimi gələcək, köhnəsi saxlanılır.";
  if (c.state === "AWAITING_APPROVAL" && c.price_status === "UNKNOWN") {
    text += "\n\n✍️ Qiymət NAMƏLUMDUR. Davam etmək üçün maksimum məbləği yazın, məs: \"max 2 AZN\" və ya \"max 20 kredit\".";
    const st = await getState(env.DB, chat);
    await setState(env.DB, chat, { ...st, await: "ceiling", k: c.id });
  }
  return [msg(text, await correctionKeyboard(env.DB, c, p))];
}

async function characterPicker(env: BotEnv, v: string, next: Record<string, unknown>, title: string): Promise<TgCall[]> {
  const chars = await charactersInVersion(env.DB, v);
  const rows: Keyboard = [];
  for (const c of chars) rows.push([await btn(env.DB, c.display_name, { ...next, v, c: c.id })]);
  rows.push([await btn(env.DB, "Digər", { a: "custom", v })]);
  return [msg(title, rows)];
}

const SIMPLE_VOPT: Record<string, { kind: CorrectionKind; params: Record<string, unknown> }> = {
  delivery: { kind: "DELIVERY", params: { identity_change: false } },
  natural: { kind: "PRONUNCIATION", params: { natural: true } },
  faster: { kind: "SPEED", params: { tempo: 1.05 } },
  slower: { kind: "SPEED", params: { tempo: 0.95 } },
  emo_up: { kind: "EMOTION", params: { direction: "up" } },
  emo_down: { kind: "EMOTION", params: { direction: "down" } },
  temp_voice: { kind: "VOICE", params: { identity_change: true } },
  identity: { kind: "VOICE", params: { identity_change: true } },
};

async function refreshStatus(env: BotEnv, production_id: string | null | undefined) {
  if (production_id) await syncStatus(env, loadBudget(env.BUDGET_JSON), production_id, month());
}

async function pause(env: BotEnv, v: string): Promise<TgCall[]> {
  const ver = await getVersion(env.DB, v);
  if (ver?.production_id) {
    await prod.pauseProduction(env.DB, ver.production_id);
    await refreshStatus(env, ver.production_id);
  }
  return [msg("⏸ İstehsal dayandırıldı. Davam üçün status mesajında ▶️ Davam.")];
}

const RESUME_AZ: Record<string, string> = {
  budget_approval_pending: "Əvvəlcə gözləyən büdcə təsdiqinə cavab verin.", unknown_production: "İstehsal tapılmadı.",
};
const RETRY_AZ: Record<string, string> = {
  no_failed_step: "Uğursuz addım yoxdur.", paid_outcome_unknown: "Ödənişli sorğunun nəticəsi bəlli deyil: avtomatik təkrar olunmur. Əvvəl Higgsfield-də yoxlayın.",
  paid_retry_needs_approval: "Bu addım ödənişlidir: təkrar üçün ayrıca təsdiq lazımdır (xərc əvvəl göstəriləcək).",
};

const PROD_ACTIONS = new Set(["ppause", "presume", "pretry", "pcancelq", "pcancel", "pscenes", "perr", "phist"]);

async function productionAction(env: BotEnv, chat: string, p: any): Promise<TgCall[]> {
  const id: string = p.p;
  switch (p.a) {
    case "ppause": { await prod.pauseProduction(env.DB, id); await refreshStatus(env, id); return []; }
    case "presume": {
      const r = await prod.resumeProduction(env.DB, id);
      await refreshStatus(env, id);
      return r.ok ? [] : [msg(`▶️ Davam etmək olmadı. ${RESUME_AZ[r.reason!] ?? r.reason}`)];
    }
    case "pretry": {
      const r = await prod.retryStep(env.DB, id, p.s ?? null);
      await refreshStatus(env, id);
      return [msg(r.ok ? `🔁 Addım yenidən növbədədir: ${r.step}` : `🔁 ${RETRY_AZ[r.reason!] ?? r.reason}`)];
    }
    case "pcancelq": return [msg("✖️ İstehsal ləğv edilsin? Ödənişə çatmamış rezervlər buraxılacaq, fayllar silinmir.",
      [[await btn(env.DB, "Bəli, ləğv et", { a: "pcancel", p: id }), await btn(env.DB, "Xeyr", { a: "noop" })]])];
    case "pcancel": {
      const r = await prod.cancelProduction(env.DB, id);
      await refreshStatus(env, id);
      return [msg(`✖️ Ləğv edildi. Buraxılan rezerv: ${r.released ?? 0}.${r.open_paid_ops ? ` Nəticəsi bəlli olmayan ödənişli sorğu: ${r.open_paid_ops} (yoxlanmalıdır).` : ""}`)];
    }
    case "pscenes": {
      const rows = (await env.DB.prepare(`SELECT s.id, a.version_id, v.status FROM scenes s LEFT JOIN scene_active a ON a.scene_id=s.id
        LEFT JOIN scene_versions v ON v.id=a.version_id WHERE s.production_id=? ORDER BY s.idx`).bind(id).all<any>()).results;
      if (!rows.length) return [msg("Səhnə yoxdur.")];
      const kb: Keyboard = [];
      for (const r of rows.slice(0, 24)) {
        const icon = r.status === "APPROVED" ? "✅" : r.version_id ? "🔄" : "⚪";
        kb.push([r.version_id ? await btn(env.DB, `${icon} ${r.id}`, { a: "open", v: r.version_id }) : await btn(env.DB, `${icon} ${r.id} · 📥 klip`, { a: "clipup", s: r.id, p: id })]);
      }
      return [msg("🎬 Səhnəni seçin (aç, düzəlt və ya yenidən generasiya):", kb)];
    }
    case "perr": {
      const e = await prod.errors(env.DB, id);
      const L = ["⚠️ Xətalar"];
      for (const s of e.steps) L.push(`• Addım ${s.name}: ${s.error ?? "?"}`);
      for (const o of e.ops) L.push(`• ${o.kind}: ${o.state}${o.error ? ` (${String(o.error).slice(0, 80)})` : ""}`);
      for (const c of e.corrections) L.push(`• Düzəliş ${KIND_AZ[c.kind] ?? c.kind}: ${c.block_reason ?? "uğursuz"}`);
      if (L.length === 1) L.push("Xəta yoxdur.");
      return [msg(L.join("\n"))];
    }
    case "phist": {
      const h = await prod.history(env.DB, id);
      return [msg(["📜 Son hadisələr", ...h.map(x => `${x.ts.slice(5, 16).replace("T", " ")} ${x.text}`)].join("\n") || "Tarixçə boşdur.")];
    }
  }
  return [msg("Naməlum əmr.")];
}

async function creditButtons(env: BotEnv, receipt: string): Promise<Keyboard> {
  const b = (t: string, n: number | null, k: CreditKind) => btn(env.DB, t, { a: n == null ? "credx" : "cred", r: receipt, n, kind: k });
  return [
    [await b("10 kredit", 10, "paid"), await b("20 kredit", 20, "paid"), await b("Başqa", null, "paid")],
    [await b("Promo/pulsuz", 0, "promo"), await b("❌ Uğursuz oldu (10 kr)", 10, "failed_paid")],
  ];
}

const FLAG_AZ: Record<string, string> = {
  unexpected_credit_consumption: "gözləniləndən çox kredit sərf olunub (130% qaydası)",
  monthly_credit_limit_exceeded: "aylıq kredit limiti keçildi",
  no_approved_package_budget: "bu səhnə üçün əvvəlcədən təsdiqlənmiş paket büdcəsi yox idi",
};

async function creditsReply(env: BotEnv, receipt: string, n: number, kind: CreditKind): Promise<TgCall[]> {
  const r = await recordCredits(env.DB, loadBudget(env.BUDGET_JSON), receipt, n, kind, month());
  if (!r.ok) return [msg(`Kredit qeyd olunmadı: ${r.reason}`)];
  if (r.already) return [msg(`ℹ️ Bu klip üçün kredit artıq qeyd olunub: ${r.credits}. Təkrar yazılmadı.`)];
  const rc = await env.DB.prepare("SELECT production_id FROM footage_receipts WHERE id=?").bind(receipt).first<any>();
  await refreshStatus(env, rc?.production_id);
  const L = [`💳 Qeyd olundu: ${n} ${kind === "promo" ? "promo kredit (büdcəyə düşmür)" : "kredit"}${kind === "failed_paid" ? " · uğursuz generasiya" : ""}.`];
  const flags = r.flags ?? [];
  if (flags.length) L.push(...flags.map(f => `⚠️ ${FLAG_AZ[f] ?? f}`));
  if (flags.some(f => f !== "no_approved_package_budget")) L.push("⏸ İstehsal dayandırıldı: davam üçün status mesajında ▶️ Davam (sizin qərarınız).");
  return [msg(L.join("\n"))];
}

export async function sendBudgetCard(env: BotEnv, token: string) {
  if (!env.OWNER_CHAT_ID) return { ok: false, reason: "no_owner_chat" };
  const a = await env.DB.prepare("SELECT * FROM approvals WHERE token=?").bind(token).first<any>();
  if (!a || a.state !== "PENDING") return { ok: false, reason: "not_pending" };
  const d = JSON.parse(a.details_json || "{}");
  const hard = (d.violations || []).some((v: any) => v.hard);
  const unit = a.unit === "CREDIT" ? "kredit" : "AZN";
  const L = [`⚠️ Limit: ${d.kind ?? "əməliyyat"}${d.scene_id ? ` · ${d.scene_id}` : ""}`];
  for (const v of d.violations || []) L.push(`• ${v.scope}: istifadə ${n2(v.used)} + bu ${n2(v.next)} > limit ${n2(v.limit)} ${unit}${v.hard ? " (SƏRT)" : ""}`);
  const kb: Keyboard = [];
  if (hard) L.push("Sərt limit heç bir təsdiqlə keçilmir. Əməliyyat dayandırıldı.");
  else kb.push([await btn(env.DB, "✅ Bir dəfə icazə ver", { a: "bapprove", tok: token }), await btn(env.DB, "❌ Dayandır", { a: "breject", tok: token })]);
  if (hard) kb.push([await btn(env.DB, "Başa düşdüm", { a: "breject", tok: token })]);
  await deliver(env, env.OWNER_CHAT_ID, [msg(L.join("\n"), kb)]);
  return { ok: true };
}
const n2 = (x: number) => String(Math.round(x * 100) / 100).replace(".", ",");

async function onCallback(env: BotEnv, chat: string, data: string): Promise<TgCall[]> {
  const tok = data.startsWith("t:") ? data.slice(2) : "";
  // Buttons expire after 14 days (an old card must not act on a newer state by surprise).
  const row = await env.DB.prepare("SELECT payload_json, state_key, state_ver, once, used_at FROM tg_tokens WHERE token=? AND created_at >= strftime('%Y-%m-%dT%H:%M:%SZ','now','-14 days')").bind(tok).first<any>();
  if (!row) return [msg("Bu düymənin vaxtı keçib. Səhnə kartını yenidən açın.")];
  const p = JSON.parse(row.payload_json);
  // R-243: the state behind this button changed since it was drawn -> the button is dead immediately.
  if (row.state_key && row.state_ver != null && (await stateVer(env.DB, row.state_key)) !== row.state_ver) {
    await deliver(env, chat, [msg("♻️ Bu kart köhnəlib: vəziyyət artıq dəyişib, heç nə edilmədi.")]);
    const out: TgCall[] = [];
    if (typeof p.v === "string" && (await getVersion(env.DB, p.v))) {
      const act = await env.DB.prepare("SELECT version_id FROM scene_active WHERE scene_id=?").bind(String(p.v).replace(/_V\d+$/, "")).first<any>();
      if (act) await sendSceneCard(env, act.version_id);
    }
    if (typeof p.p === "string") await refreshStatus(env, p.p);
    return out;
  }
  // R-244: one press only for actions that change something (double tap, Telegram retry, two devices).
  if (row.once) {
    const r = await env.DB.prepare("UPDATE tg_tokens SET used_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE token=? AND used_at IS NULL").bind(tok).run();
    if (r.meta.changes === 0) return [msg("ℹ️ Bu əməliyyat artıq icra olunub, təkrar edilmədi.")];
  }
  if (p.a === "noop") return [];
  if (PROD_ACTIONS.has(p.a)) return productionAction(env, chat, p);
  const v: string = p.v;
  const st = await getState(env.DB, chat);
  if (v) await setState(env.DB, chat, { ...st, v, await: null });

  switch (p.a) {
    case "approve": {
      const r = await approveVersion(env.DB, v, "owner");
      if (r.ok) await refreshStatus(env, (await getVersion(env.DB, v))?.production_id);
      return [msg(r.ok ? `✅ ${v} təsdiqləndi və aktiv versiyadır.` : `Təsdiq olmadı: ${r.reason}`)];
    }
    case "voice": return characterPicker(env, v, { a: "vchar" }, "🎙 Hansı personajın səsi?");
    case "vchar": {
      const c = await getCharacter(env.DB, p.c);
      const rows: Keyboard = [];
      for (const o of VOICE_OPTIONS) {
        if (o.temp_only && c.scope !== "EPISODE") continue;
        if (o.perm_only && c.scope !== "PERMANENT") continue;
        rows.push([await btn(env.DB, o.text, { a: "vopt", v, c: p.c, o: o.o })]);
      }
      return [msg(`🎙 ${c.display_name}: nə dəyişsin?`, rows)];
    }
    case "vopt": {
      if (p.o === "upload") { await setState(env.DB, chat, { v, c: p.c, await: "upload", kind: "DELIVERY" }); return [msg("📤 Replikanın yeni səs yazısını göndərin (voice və ya audio fayl). Video toxunulmaz qalacaq.")]; }
      if (p.o === "custom") { await setState(env.DB, chat, { v, c: p.c, await: "custom" }); return [msg("✏️ Nəyi dəyişmək lazımdır? Yazın (Azərbaycan, ingilis və ya rus dilində).")]; }
      const s = SIMPLE_VOPT[p.o];
      return correction(env, chat, { v, kind: s.kind, c: p.c, params: s.params });
    }
    case "pron": return characterPicker(env, v, { a: "kchar", k: "PRONUNCIATION", params: { natural: true } }, "🗣 Kimin tələffüzü?");
    case "lips": return characterPicker(env, v, { a: "klips" }, "👄 Kimin dodaq sinxronu?");
    case "klips": return [msg("👄 Preview-da səs ağızdan tez, yoxsa gec gəlir? Səsi sürüşdürək (pulsuz):", [
      [await btn(env.DB, "Səs 0,16 s əvvələ", { a: "kchar", v, c: p.c, k: "LIPSYNC", params: { shift_ms: -160 } }), await btn(env.DB, "Səs 0,08 s əvvələ", { a: "kchar", v, c: p.c, k: "LIPSYNC", params: { shift_ms: -80 } })],
      [await btn(env.DB, "Səs 0,08 s sonraya", { a: "kchar", v, c: p.c, k: "LIPSYNC", params: { shift_ms: 80 } }), await btn(env.DB, "Səs 0,16 s sonraya", { a: "kchar", v, c: p.c, k: "LIPSYNC", params: { shift_ms: 160 } })],
      [await btn(env.DB, "Başqa yollar (xərc göstərilir)", { a: "kchar", v, c: p.c, k: "LIPSYNC", params: {} })]])];
    case "emo": return characterPicker(env, v, { a: "kemo" }, "🎭 Kimin emosiyası?");
    case "kemo": return [msg("🎭 Necə?", [[await btn(env.DB, "Artsın", { a: "vopt", v, c: p.c, o: "emo_up" }), await btn(env.DB, "Azalsın", { a: "vopt", v, c: p.c, o: "emo_down" })]])];
    case "kchar": return correction(env, chat, { v, kind: p.k, c: p.c, params: p.params ?? {} });
    case "audio": return [msg("🔊 Səsdə nə düzəlsin?", [
      [await btn(env.DB, "Səsi artır", { a: "aud", v, o: "up" }), await btn(env.DB, "Səsi azalt", { a: "aud", v, o: "down" })],
      [await btn(env.DB, "Fon küyünü təmizlə", { a: "aud", v, o: "noise" }), await btn(env.DB, "Səs effekti", { a: "aud", v, o: "sfx" })]])];
    case "aud": {
      const m: Record<string, [CorrectionKind, Record<string, unknown>]> = { up: ["VOLUME", { gain_db: 3 }], down: ["VOLUME", { gain_db: -3 }], noise: ["NOISE", {}], sfx: ["SFX", {}] };
      const [kind, params] = m[p.o];
      return correction(env, chat, { v, kind, params });
    }
    case "visual": return correction(env, chat, { v, kind: "VISUAL" });
    case "timing": return [msg("⏱ Vaxtda nə dəyişsin?", [
      [await btn(env.DB, "Son 1 san kəs", { a: "tim", v, o: "end1" }), await btn(env.DB, "Son 2 san kəs", { a: "tim", v, o: "end2" })],
      [await btn(env.DB, "Əvvəldən 1 san kəs", { a: "tim", v, o: "start1" }), await btn(env.DB, "Dodaq sinxronu", { a: "lips", v })]])];
    case "tim": {
      const params = p.o === "start1" ? { trim_start_ms: 1000 } : { trim_end_ms: p.o === "end2" ? 2000 : 1000 };
      return correction(env, chat, { v, kind: "DURATION", params });
    }
    case "regen": return correction(env, chat, { v, kind: "FULL_REGEN", params: { method: "full_regen" } });
    case "custom": await setState(env.DB, chat, { v, await: "custom" }); return [msg("✏️ Nəyi dəyişmək lazımdır? Yazın (Azərbaycan, ingilis və ya rus dilində).")];
    case "prev": {
      const ver = await getVersion(env.DB, v);
      const r = await restoreVersion(env.DB, ver.scene_id, null, "owner");
      if (!r.ok) return [msg(r.reason === "no_previous_version" ? "Əvvəlki versiya yoxdur." : `Bərpa olmadı: ${r.reason}`)];
      return [msg(`↩️ Aktiv versiya: ${r.version_id}. Heç nə silinmədi, xərc 0.`)];
    }
    case "pause": return pause(env, v);
    case "open": { await sendSceneCard(env, v); return []; }
    case "prevok": {
      const ver = await getVersion(env.DB, v);
      const ok = await env.DB.prepare("SELECT id FROM scene_versions WHERE scene_id=? AND status='APPROVED' AND id!=? ORDER BY version_no DESC LIMIT 1").bind(ver.scene_id, v).first<any>();
      if (!ok) return [msg("Başqa təsdiqlənmiş versiya yoxdur.")];
      const r = await restoreVersion(env.DB, ver.scene_id, ok.id, "owner");
      return [msg(r.ok ? `↩️ Aktiv versiya: ${r.version_id} (son təsdiqlənmiş). Heç nə silinmədi, xərc 0.` : `Bərpa olmadı: ${r.reason}`)];
    }
    case "cmp": {
      const ver = await getVersion(env.DB, v);
      const parent = ver?.parent_id ? await getVersion(env.DB, ver.parent_id) : null;
      if (!parent) return [msg("Müqayisə üçün əvvəlki versiya yoxdur.")];
      const fid = async (a: string | null) => a ? (await env.DB.prepare("SELECT tg_file_id FROM assets WHERE id=?").bind(a).first<any>())?.tg_file_id : null;
      const before = await fid(parent.video_asset_id), after = await fid(ver.video_asset_id);
      const calls: TgCall[] = [];
      if (before) calls.push({ method: "sendVideo", payload: { video: before, caption: `Əvvəl: ${parent.id}`, disable_notification: true } });
      if (after && after !== before) calls.push({ method: "sendVideo", payload: { video: after, caption: `Sonra: ${ver.id}`, disable_notification: true } });
      if (!calls.length) return [msg("🔍 Preview faylları Telegram-da yoxdur (R2 hələ aktiv deyil). Runner preview hazırlayanda göndəriləcək.")];
      if (after === before) calls.push(msg("ℹ️ Video eynidir (yalnız səs dəyişib), dinləyib müqayisə edin."));
      return calls;
    }
    case "clipup": {
      const scene = p.s ?? (await getVersion(env.DB, v))?.scene_id;
      const ver = v ? await getVersion(env.DB, v) : null;
      await setState(env.DB, chat, { ...st, await: "clip", scene, prod: p.p ?? ver?.production_id ?? null });
      return [msg(`📥 ${scene} üçün Higgsfield klipini göndərin (video kimi). Sonra sərf olunan krediti seçəcəksiniz.`)];
    }
    case "cred": return creditsReply(env, p.r, Number(p.n), p.kind);
    case "credx": { await setState(env.DB, chat, { ...st, await: "credits", r: p.r, kind: p.kind }); return [msg("💳 Neçə kredit sərf olundu? Rəqəmlə yazın (məs: 15).")]; }
    case "bapprove": case "breject": {
      const r = await decide(env.DB, { token: p.tok, action: p.a === "bapprove" ? "allow_op" : "stop", actor: "owner" });
      return [msg(r.ok ? (p.a === "bapprove" ? "✅ Bir dəfəlik icazə verildi. Sərt limit yenə qüvvədədir." : "❌ Əməliyyat dayandırıldı.") : `Olmadı: ${r.reason === "hard_limit" ? "sərt limit təsdiqlə keçilmir" : r.reason}`)];
    }
    case "capprove": {
      const r = await approveCorrection(env.DB, p.k, "owner");
      return [msg(r.ok ? "✅ Təsdiqləndi, növbəyə qoyuldu. Xərc bitəndən sonra bildiriləcək." : `Təsdiq olmadı: ${r.reason}`)];
    }
    case "ccancel": { const r = await cancelCorrection(env.DB, p.k, "owner"); return [msg(r.ok ? "❌ Düzəliş ləğv edildi." : "Ləğv etmək olmadı.")]; }
    case "cauth": {
      const r = await authorizeIdentity(env.DB, loadBudget(env.BUDGET_JSON), loadRegen(env.REGEN_JSON), p.k, "owner", month());
      if (!r.ok || !r.plan) return [msg("Bu düzəliş üçün icazə lazım deyil.")];
      return correctionReply(env, chat, r.correction, r.plan);
    }
    case "calt": {
      const c = await getCorrection(env.DB, p.k);
      await cancelCorrection(env.DB, c.id, "owner");
      return correction(env, chat, { v: c.base_version_id, kind: c.kind, c: c.character_id, params: { ...JSON.parse(c.params_json), method: p.m }, instruction: c.instruction });
    }
    case "cupload": {
      const c = await getCorrection(env.DB, p.k);
      await setState(env.DB, chat, { v: c.base_version_id, c: c.character_id, await: "upload", kind: c.kind, from: c.id });
      return [msg("📤 Replikanın yeni səs yazısını göndərin. Video toxunulmaz qalacaq.")];
    }
  }
  return [msg("Naməlum əmr.")];
}

async function onText(env: BotEnv, chat: string, text: string): Promise<TgCall[]> {
  const st = await getState(env.DB, chat);
  const scene = text.match(/^\/scene\s+(\S+)/);
  if (scene) {
    const v = (await getVersion(env.DB, scene[1])) ?? await env.DB.prepare("SELECT v.* FROM scene_active a JOIN scene_versions v ON v.id=a.version_id WHERE a.scene_id=?").bind(scene[1]).first<any>();
    if (!v) return [msg("Belə səhnə tapılmadı.")];
    await sendSceneCard(env, v.id);
    return [];
  }
  if (st.await === "credits") {
    const m = text.match(/(\d+(?:[.,]\d+)?)/);
    if (!m) return [msg("Rəqəmlə yazın, məs: 15.")];
    await setState(env.DB, chat, { ...st, await: null });
    return creditsReply(env, st.r, parseFloat(m[1].replace(",", ".")), st.kind ?? "paid");
  }
  if (st.await === "ceiling") {
    const m = text.toLocaleLowerCase("az").match(/(\d+(?:[.,]\d+)?)\s*(azn|manat|kr|kredit|credit|кредит)?/);
    if (!m) return [msg("Məbləği rəqəmlə yazın, məs: \"max 2 AZN\".")];
    const amount = parseFloat(m[1].replace(",", "."));
    const credits = !!m[2] && /^(kr|kredit|credit|кредит)/.test(m[2]);
    const r = await approveCorrection(env.DB, st.k, "owner", credits ? { max_credits: amount } : { max_azn: amount });
    await setState(env.DB, chat, { ...st, await: null });
    return [msg(r.ok ? `✅ Maksimum ${amount} ${credits ? "kredit" : "AZN"} ilə təsdiqləndi. Faktiki xərc sonra bildiriləcək.` : `Təsdiq olmadı: ${r.reason}`)];
  }
  if (!st.v) return [msg("Əvvəlcə səhnə kartını açın: /scene EP01_SC03")];
  const v: string = st.v;
  const chars = await charRefs(env.DB, v);
  const it = parseIntent(text, chars);
  if (st.await === "custom" && !it.character_id && st.c) it.character_id = st.c;
  await setState(env.DB, chat, { ...st, await: null });

  switch (it.kind) {
    case "RESTORE": {
      const ver = await getVersion(env.DB, v);
      const r = await restoreVersion(env.DB, ver.scene_id, null, "owner");
      return [msg(r.ok ? `↩️ Aktiv versiya: ${r.version_id}. Heç nə silinmədi, xərc 0.` : r.reason === "no_previous_version" ? "Əvvəlki versiya yoxdur." : `Bərpa olmadı: ${r.reason}`)];
    }
    case "APPROVE": { const r = await approveVersion(env.DB, v, "owner"); return [msg(r.ok ? `✅ ${v} təsdiqləndi.` : `Təsdiq olmadı: ${r.reason}`)]; }
    case "PAUSE": return pause(env, v);
  }
  const needsChar = ["VOICE", "DELIVERY", "PRONUNCIATION", "SPEED", "EMOTION", "LIPSYNC"].includes(it.kind);
  if (needsChar && !it.character_id) {
    if (chars.length === 1) it.character_id = chars[0].id;
    else return characterPicker(env, v, { a: "kchar", k: it.kind, params: it.params }, `${KIND_AZ[it.kind]}: kimin?`);
  }
  const calls = await correction(env, chat, { v, kind: it.kind as CorrectionKind, c: it.character_id, params: it.params, instruction: text });
  if (it.kind === "CUSTOM") {
    // Not understood: keep the request on record, never guess, offer the buttons instead.
    calls.push(msg("Düymələrdən birini seçin və ya başqa sözlə yazın:", await sceneKeyboard(env.DB, v)));
  }
  return calls;
}

async function onUpload(env: BotEnv, chat: string, file: { file_id: string; duration?: number; mime_type?: string }): Promise<TgCall[]> {
  const st = await getState(env.DB, chat);
  if (st.await !== "upload" || !st.v || !st.c) return [msg("Səs yazısını hansı replika üçün göndərdiyinizi bilmirəm. Əvvəl 🎙 Səsi dəyiş → personaj → 📤 seçin.")];
  await setState(env.DB, chat, { ...st, await: null });
  if (st.from) await cancelCorrection(env.DB, st.from, "owner");
  return correction(env, chat, { v: st.v, kind: st.kind ?? "DELIVERY", c: st.c,
    params: { upload: true, upload_file: { telegram_file_id: file.file_id, duration: file.duration ?? null, mime: file.mime_type ?? null }, method: "replace_segment_upload" } });
}

async function onClip(env: BotEnv, chat: string, file: ClipFile, caption: string | undefined): Promise<TgCall[]> {
  const st = await getState(env.DB, chat);
  const capScene = caption?.match(/\b(EP[A-Za-z0-9]+_SC\d+)\b/)?.[1];
  const scene = capScene ?? (st.await === "clip" ? st.scene : null);
  if (!scene) return [msg("📥 Bu klip hansı səhnə üçündür? Status mesajında 🎬 Səhnələr → səhnə → 📥 klip seçin, və ya klipin altına səhnə kodunu yazın (məs: EP01_SC03).")];
  const sc = await env.DB.prepare("SELECT production_id, shot_plan_json FROM scenes WHERE id=?").bind(scene).first<any>();
  const expected = sc?.shot_plan_json ? (JSON.parse(sc.shot_plan_json).duration_s ?? null) : null;
  const r = await receiveClip(env.DB, { production_id: sc?.production_id ?? st.prod ?? null, scene_id: scene, file, expected_s: expected });
  await setState(env.DB, chat, { ...st, await: null });
  if (r.duplicate) return [msg(`ℹ️ Bu klip artıq qəbul olunub (${r.receipt.id}). Təkrar qeyd edilmədi, kredit də ikinci dəfə yazılmayacaq.`)];
  const L = [`📥 Qəbul edildi: ${scene} · ${r.receipt.id}`];
  if (r.warnings.includes("too_big_for_bot")) L.push(TOO_BIG_HELP_AZ);
  if (r.warnings.includes("invalid_duration")) L.push(`⚠️ Müddət gözləniləndən fərqlidir (${file.duration ?? "?"} san${expected ? `, plan ${expected} san` : ""}). Yoxlayın.`);
  if (r.warnings.includes("portrait_clip_master_is_16x9")) L.push("⚠️ Klip şaquli (9:16) gəlib: master formatı 16:9-dur (D-41).");
  L.push("💳 Higgsfield-də neçə kredit sərf olundu?");
  await refreshStatus(env, r.receipt.production_id);
  return [msg(L.join("\n"), await creditButtons(env, r.receipt.id))];
}

/** Entry point for one Telegram update. Never throws to the webhook (Telegram would retry the update). */
export async function handleUpdate(env: BotEnv, u: any) {
  const chat = String(u?.callback_query?.message?.chat?.id ?? u?.message?.chat?.id ?? "");
  if (!chat || !env.OWNER_CHAT_ID || chat !== String(env.OWNER_CHAT_ID)) return { ok: true, ignored: true };   // owner only (R-107)
  try {
    // Telegram re-sends an update until it gets 200: process each update_id once (R-244).
    if (typeof u.update_id === "number") {
      const r = await env.DB.prepare("INSERT OR IGNORE INTO tg_updates (update_id) VALUES (?)").bind(u.update_id).run();
      if (r.meta.changes === 0) return { ok: true, duplicate: true };
    }
    let calls: TgCall[] = [];
    if (u.callback_query) {
      calls = await onCallback(env, chat, String(u.callback_query.data ?? ""));
      calls.unshift({ method: "answerCallbackQuery", payload: { callback_query_id: u.callback_query.id } });
    } else if (u.message?.video || (u.message?.document && /^video\//.test(u.message.document.mime_type ?? ""))) {
      calls = await onClip(env, chat, u.message.video ?? u.message.document, u.message.caption);
    } else if (u.message?.voice || u.message?.audio || (u.message?.document && /^audio\//.test(u.message.document.mime_type ?? ""))) {
      calls = await onUpload(env, chat, u.message.voice ?? u.message.audio ?? u.message.document);
    } else if (typeof u.message?.text === "string") {
      calls = await onText(env, chat, u.message.text);
    }
    if (calls.length) await deliver(env, chat, calls);
    return { ok: true, calls: calls.length };
  } catch (e: any) {
    await env.DB.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES ('telegram', 'error', ?)").bind(JSON.stringify({ error: String(e?.message ?? e).slice(0, 300) })).run();
    await deliver(env, chat, [msg("⚠️ Xəta oldu, heç nə dəyişdirilmədi. Yenidən cəhd edin.")]);
    return { ok: false };
  }
}
