// Telegram cards for scene review and corrections (R-173..R-176). User-facing text is Azerbaijani.
import { newToken } from "../approvals";
import type { Plan, MethodOption } from "../regen/planner";

export interface Button { text: string; callback_data: string }
export type Keyboard = Button[][];

// Actions that change something: one press only (R-244). Menus can be pressed again.
export const ONCE_ACTIONS = new Set(["approve", "capprove", "ccancel", "cauth", "calt", "regen", "prev", "prevok", "pause",
  "presume", "pcancel", "pretry", "ppause", "cred", "bapprove", "breject"]);

/** The state a button belongs to: when it changes, the button stops working (R-243). */
export function stateKeyFor(p: Record<string, unknown>): string | null {
  if (typeof p.k === "string") return `corr:${p.k}`;
  if (typeof p.tok === "string") return `appr:${p.tok}`;
  if (typeof p.v === "string") return `scene:${p.v.replace(/_V\d+$/, "")}`;
  if (typeof p.p === "string") return `prod:${p.p}`;
  return null;
}

export async function stateVer(db: D1Database, key: string): Promise<number> {
  const r = await db.prepare("SELECT ver FROM state_versions WHERE key=?").bind(key).first<{ ver: number }>();
  return r?.ver ?? 0;
}

export async function btn(db: D1Database, text: string, payload: Record<string, unknown>): Promise<Button> {
  const token = newToken();
  const key = stateKeyFor(payload);
  const ver = key ? await stateVer(db, key) : null;
  await db.prepare("INSERT INTO tg_tokens (token, payload_json, state_key, state_ver, once) VALUES (?, ?, ?, ?, ?)")
    .bind(token, JSON.stringify(payload), key, ver, ONCE_ACTIONS.has(String(payload.a)) ? 1 : 0).run();
  return { text, callback_data: `t:${token}` };   // 14 bytes, far below the 64-byte limit
}

const n = (x: number | null | undefined, d = 2) => (x == null ? "?" : String(Math.round(x * 10 ** d) / 10 ** d).replace(".", ","));

export const REASON_AZ: Record<string, string> = {
  source_audio_unavailable: "orijinal səs faylı yoxdur",
  source_video_unavailable: "orijinal video faylı yoxdur",
  no_dialogue_for_character: "bu personajın bu səhnədə replikası yoxdur",
  overlapping_dialogue: "replika başqa personajın danışığı ilə üst-üstə düşür, təmiz ayırmaq olmur",
  needs_owner_recording: "sizin səs yazınız lazımdır",
  provider_missing: "bu iş üçün qoşulmuş xidmət yoxdur",
  capability_unverified: "xidmətin bunu bacardığı yoxlanılmayıb",
  voice_reference_pending: "personajın səs referansı hələ təsdiqlənməyib",
  voice_reference_file_missing: "səs referansı təsdiqlənib, amma faylı hələ storage-də yoxdur",
  needs_sfx_file: "əlavə ediləcək səs effekti faylı lazımdır",
  needs_shift_amount: "səsi nə qədər sürüşdürmək lazım olduğunu seçin",
  tempo_change_too_large: "sürət dəyişikliyi çox böyükdür, təbii qalmaz",
  audio_provider_missing: "səs generasiyası xidməti qoşulmayıb",
  lipsync_provider_missing: "lip-sync xidməti qoşulmayıb",
  permanent_identity_needs_authorization: "daimi personajın səs kimliyini dəyişmək üçün açıq icazəniz lazımdır",
  needs_interpretation: "istəyi dəqiq başa düşmədim",
  budget_exceeded: "büdcə/kredit limiti keçilir",
  method_not_available: "seçilən üsul bu səhnə üçün mümkün deyil",
  no_method: "uyğun üsul tapılmadı",
};

export const METHOD_AZ: Record<string, string> = {
  replace_segment_upload: "Sizin yazınızla yalnız həmin replikanı əvəz etmək (pulsuz, FFmpeg)",
  replace_segment_tts: "Səs xidməti ilə yalnız həmin replikanı yenidən yaratmaq",
  higgsfield_audio_only: "Higgsfield-də yalnız səs (yoxlanılmayıb)",
  segment_tempo: "Replikanın sürətini azca dəyişmək (pulsuz, FFmpeg)",
  gain: "Səs səviyyəsini dəyişmək (pulsuz, FFmpeg)",
  denoise: "Fon küyünü təmizləmək (pulsuz, FFmpeg)",
  sfx_mix: "Səs effektini düzəltmək (pulsuz, FFmpeg)",
  timing_shift: "Səsin vaxtını azca sürüşdürmək (pulsuz, FFmpeg)",
  lipsync_local: "Lokal lip-sync xidməti",
  trim: "Kəsmək (pulsuz, FFmpeg)",
  local_video_edit: "Videonun yalnız bir hissəsini redaktə (yoxlanılmayıb)",
  shot_regen: "Yalnız bu kadrı Higgsfield-də yenidən yaratmaq",
  full_regen: "Bütün səhnəni yenidən yaratmaq",
  restore_version: "Əvvəlki versiyaya qayıtmaq (pulsuz)",
};

const NOTE_AZ: Record<string, string> = {
  permanent_identity_needs_authorization: "🔐 Daimi personajın səs kimliyi icazəsiz dəyişdirilmir.",
  voice_reference_pending: "⏳ Bu personajın səs referansı hələ təsdiqlənməyib (PENDING).",
  voice_reference_file_missing: "⏳ Səs referansı təsdiqlənib, amma faylı storage-də yoxlanılmayıb: süni səs yaradılmır.",
  overlapping_dialogue: "⚠️ Replikalar üst-üstə düşür: təmiz əvəz mümkün deyil, alternativlərə baxın.",
  mixed_track_only: "⚠️ Səhnədə yalnız qarışıq səs var: replikanın altındakı fon səsi başqa sakit hissədən götürülən fonla doldurulur. Nəticəni mütləq dinləyin.",
  budget_exceeded: "⛔ Büdcə və ya kredit limiti bu işə imkan vermir.",
  trim_reencodes_video_edges: "ℹ️ Dəqiq kəsmə üçün video yenidən kodlanır, məzmun dəyişmir.",
  video_regen_replaces_native_audio_keep_approved_audio_if_timing_matches: "ℹ️ Video yenidən yaradılsa, vaxt uyğun gələrsə təsdiqlənmiş səs saxlanılır.",
};

function cost(o: MethodOption | null): string {
  if (!o) return "—";
  if (!o.paid) return "0 (pulsuz, lokal)";
  if (o.price_status === "UNKNOWN") return "NAMƏLUM: icra üçün maksimum məbləği siz təsdiqləməlisiniz";
  return o.unit === "CREDIT" ? `${n(o.est)} kredit` : `${n(o.est)} AZN`;
}

export function sceneCardText(v: any, scene_cost: { credits: number; azn: number }, extra: { status?: string; preview_url?: string | null } = {}) {
  const lines = [
    `🎬 ${v.id}${v.label ? ` · ${v.label}` : ""}`,
    `Status: ${extra.status ?? (v.status === "APPROVED" ? "✅ təsdiqlənib" : v.status === "REJECTED" ? "❌ rədd edilib" : "⏳ baxış gözləyir")}`,
    `Bu versiyanın xərci: ${n(v.credits)} kredit · ${n(v.azn)} AZN`,
    `Səhnənin ümumi xərci: ${n(scene_cost.credits)} kredit · ${n(scene_cost.azn)} AZN`,
  ];
  if (v.provider) lines.push(`Provider: ${v.provider}${v.model ? ` / ${v.model}` : ""}`);
  if (extra.preview_url) lines.push(`Preview: ${extra.preview_url}`);
  return lines.join("\n");
}

export async function sceneKeyboard(db: D1Database, version_id: string): Promise<Keyboard> {
  const b = (t: string, a: string) => btn(db, t, { a, v: version_id });
  return [
    [await b("✅ Təsdiq", "approve"), await b("🎙 Səsi dəyiş", "voice")],
    [await b("🗣 Tələffüz", "pron"), await b("👄 Lip-sync", "lips"), await b("🎭 Emosiya", "emo")],
    [await b("🔊 Səs", "audio"), await b("🖼 Görüntü", "visual"), await b("⏱ Vaxt", "timing")],
    [await b("🔄 Səhnəni yenidən", "regen"), await b("✏️ Öz düzəlişim", "custom")],
    [await b("↩️ Əvvəlki versiya", "prev"), await b("⏸ Pauza", "pause")],
    [await b("🔍 Əvvəl/Sonra", "cmp"), await b("📥 Klip yüklə", "clipup"), await b("↩️ Son təsdiqlənmiş", "prevok")],
  ];
}

export function planText(title: string, p: Plan): string {
  const L = [`🔧 ${title}`];
  if (p.chosen) L.push(`Üsul: ${METHOD_AZ[p.chosen.method] ?? p.chosen.method}`);
  else L.push(`⛔ İcra olunmur: ${REASON_AZ[p.blocked_reason ?? ""] ?? p.blocked_reason}`);
  L.push(
    `Səhnənin indiki xərci: ${n(p.scene_cost.credits)} kredit · ${n(p.scene_cost.azn)} AZN`,
    `Düzəlişin təxmini xərci: ${cost(p.chosen)}`,
    `Tam yenidən generasiya: ${p.full_regen.credits == null ? "NAMƏLUM" : `${n(p.full_regen.credits)} kredit (müşahidə olunan qiymət)`}`,
  );
  if (p.savings_credits != null && p.chosen) L.push(`Qənaət: ${n(p.savings_credits)} kredit`);
  L.push(`Qalan kredit: ${n(p.remaining.credits)} · Aylıq qalan büdcə: ${n(p.remaining.azn_auto)} AZN (sərt limitə ${n(p.remaining.azn_hard)} AZN)`);
  L.push(`Ödənişli xarici xidmət: ${p.requires_paid ? "bəli, sizin təsdiqinizlə" : "yox"}`);
  if (p.chosen?.quality_risk === "room_tone_fill" || p.chosen?.preserves?.length) {
    L.push(`Saxlanılır: ${(p.chosen?.preserves ?? []).map(x => PRESERVE_AZ[x] ?? x).join(", ")}`);
  }
  for (const k of p.notes) if (NOTE_AZ[k]) L.push(NOTE_AZ[k]);
  const alts = p.options.filter(o => o !== p.chosen && o.method !== p.chosen?.method);
  if (alts.length) {
    L.push("", "Digər yollar:");
    for (const o of alts) L.push(`• ${METHOD_AZ[o.method] ?? o.method}: ${o.feasible ? cost(o) : `mümkün deyil (${REASON_AZ[o.reason ?? ""] ?? o.reason})`}`);
  }
  return L.join("\n");
}

const PRESERVE_AZ: Record<string, string> = {
  video: "video", other_dialogue: "digər replikalar", ambience: "fon səsi", sfx: "effektlər", music: "musiqi",
  other_shots: "digər kadrlar", approved_versions: "təsdiqlənmiş versiyalar", audio: "səs", dialogue: "dialoq",
  content_inside_range: "qalan hissə", all_versions: "bütün versiyalar",
};

/** Buttons under a correction card: approve/cancel for paid, alternatives when blocked. */
export async function correctionKeyboard(db: D1Database, c: any, p: Plan): Promise<Keyboard> {
  const rows: Keyboard = [];
  if (c.state === "AWAITING_APPROVAL" && c.price_status !== "UNKNOWN") {
    rows.push([await btn(db, `✅ Təsdiq (${cost(p.chosen)})`, { a: "capprove", k: c.id }), await btn(db, "❌ Ləğv", { a: "ccancel", k: c.id })]);
  } else if (c.state === "AWAITING_APPROVAL") {
    rows.push([await btn(db, "❌ Ləğv", { a: "ccancel", k: c.id })]);
  }
  if (c.state === "BLOCKED" && c.block_reason === "permanent_identity_needs_authorization") {
    rows.push([await btn(db, "🔐 Səs kimliyini dəyişməyə icazə verirəm", { a: "cauth", k: c.id })]);
  }
  if (c.state === "BLOCKED") {
    for (const o of p.options.filter(o => o.feasible && o.method !== c.method)) {
      rows.push([await btn(db, `${METHOD_AZ[o.method] ?? o.method} · ${cost(o)}`, { a: "calt", k: c.id, m: o.method })]);
    }
    if (p.options.some(o => o.method === "replace_segment_upload" && o.reason === "needs_owner_recording")) {
      rows.push([await btn(db, "📤 Yazımı göndərəcəm", { a: "cupload", k: c.id })]);
    }
  }
  return rows;
}

export const VOICE_OPTIONS: { o: string; text: string; temp_only?: boolean; perm_only?: boolean }[] = [
  { o: "delivery", text: "Kimlik qalsın, ifadəni yenidən et" },
  { o: "natural", text: "Tələffüz daha təbii olsun" },
  { o: "faster", text: "Daha sürətli" },
  { o: "slower", text: "Daha yavaş" },
  { o: "emo_up", text: "Emosiya artsın" },
  { o: "emo_down", text: "Emosiya azalsın" },
  { o: "temp_voice", text: "Bu müvəqqəti personajın səsini dəyiş", temp_only: true },
  { o: "identity", text: "🔐 Daimi səs kimliyini dəyiş (icazə tələb edir)", perm_only: true },
  { o: "upload", text: "📤 Öz yazımı göndərəcəm" },
  { o: "custom", text: "✏️ Öz göstərişim" },
];
