// Natural-language corrections from Telegram (R-175): Azerbaijani, English, Russian.
// Rule-based and free. Character names are never hard-coded: aliases come from the character registry.
import type { CorrectionKind } from "../regen/planner";

export type IntentKind = CorrectionKind | "APPROVE" | "RESTORE" | "PAUSE";

export interface CharacterRef { id: string; display_name: string; aliases: string[]; scope: "PERMANENT" | "EPISODE" }

export interface Intent {
  kind: IntentKind;
  character_id: string | null;
  params: Record<string, unknown>;
  keep_video: boolean;
  confident: boolean;            // false => ask the owner to confirm / pick
}

export function norm(s: string): string {
  return s.toLocaleLowerCase("az").replace(/[“”"'«».,!?;:()]/g, " ").replace(/\s+/g, " ").trim();
}

const KEEP_VIDEO = [
  /görüntü\S*\s+toxunma\S*/g, /video\S*\s+toxunma\S*/g, /şəkl\S*\s+toxunma\S*/g,
  /(don'?t|do not)\s+touch\s+the\s+(video|picture|image)/g, /keep\s+the\s+(video|picture|image)/g, /leave\s+the\s+(video|picture)\s+\S*/g,
  /(видео|картинк\S*)\s+не\s+трога\S*/g, /не\s+трога\S*\s+(видео|картинк\S*)/g,
];

const has = (t: string, words: (string | RegExp)[]) => words.some(w => (typeof w === "string" ? t.includes(w) : w.test(t)));

const W = {
  restore: ["əvvəlki versiya", "geri qayt", "əvvəlkinə qayt", "previous version", "revert", "undo", "go back", "предыдущ", "верни", "откат"],
  pause: ["dayandır", "pauza", "pause", "stop", "пауз", "останов", "стоп"],
  approve: ["təsdiq", "approve", "одобр", "утверд", "принять"],
  trim: ["qısalt", "kəs", "shorten", "trim", "cut", "сократ", "обреж", "укороти"],
  pron: ["tələffüz", "pronunc", "произнош", "произнес", "выговор"],
  lips: ["dodaq", "ağız", "lip", "губ", "синхрон"],
  faster: ["daha tez", "sürətli", "tez danış", "faster", "speed up", "быстрее"],
  slower: ["yavaş", "slower", "slow down", "медленнее"],
  emotion: ["əsəbi", "hirsli", "emosiya", "emosional", "sevincli", "kədərli", "qorxu", "emotion", "angry", "happier", "sad", "эмоци", "злее", "сердит", "радост", "грустн"],
  more: ["daha", "çox", "artır", "more", "stronger", "больше", "сильнее", "ещё", "еще"],
  less: ["az ", "azalt", "sakit", "less", "calmer", "softer", "меньше", "спокойн", "мягче"],
  louder: ["səsini artır", "səsi artır", "ucal", "bərkdən", "louder", "volume up", "громче"],
  quieter: ["səsini azalt", "səsi azalt", "yavaş səs", "quieter", "volume down", "тише"],
  noise: ["küy", "səs-küy", "fon səsi", "noise", "hiss", "шум"],
  sfx: ["effekt", "sfx", "sound effect", "звуков эффект", "эффект"],
  voice: [/səs\S*\s+(dəyiş|xoşuma gəlmə|pisdir|olmayıb)/, "başqa səs", "yeni səs", /(change|replace)\s.{0,30}voice/, "another voice", "different voice", "voice is wrong", /(поменя|смени|замени|друг)\S*\s+голос/, /голос\S*\s+(поменя|смени|замени|не нрав)/],
  natural: ["təbii", "natural", "естествен"],
  camera: ["kamera", "camera", "камер"],
  face: [" üz", "sifət", "face", "лицо", "лица"],
  visual: ["görüntü", "vizual", "şəkil", "visual", "image", "picture", "картин", "изображ", "визуал"],
  regen: ["yenidən yarat", "tam yenidən", "hamısını yenidən", "regenerate", "redo the scene", "перегенер", "заново", "сгенерируй снова"],
};

function seconds(t: string): number | null {
  const m = t.match(/(\d+(?:[.,]\d+)?)\s*(san|saniy|sec|s\b|сек)/);
  return m ? Math.round(parseFloat(m[1].replace(",", ".")) * 1000) : null;
}

export function findCharacter(t: string, chars: CharacterRef[]): string | null {
  const tokens = t.split(" ");
  const hits = new Set<string>();
  for (const c of chars) {
    for (const a of [c.display_name, ...c.aliases]) {
      const al = norm(a);
      if (al.length < 3) continue;
      if (al.includes(" ") ? t.includes(al) : tokens.some(tok => tok.startsWith(al))) { hits.add(c.id); break; }
    }
  }
  return hits.size === 1 ? [...hits][0] : null;
}

export function parseIntent(text: string, chars: CharacterRef[]): Intent {
  let t = ` ${norm(text)} `;
  let keep_video = false;
  for (const re of KEEP_VIDEO) { if (re.test(t)) { keep_video = true; t = t.replace(re, " "); } re.lastIndex = 0; }
  const character_id = findCharacter(t.trim(), chars);
  const ch = chars.find(c => c.id === character_id);
  const out = (kind: IntentKind, params: Record<string, unknown> = {}, confident = true): Intent =>
    ({ kind, character_id, params, keep_video: keep_video || !["VISUAL", "IDENTITY", "CAMERA", "FULL_REGEN"].includes(kind), confident });

  if (has(t, W.restore)) return out("RESTORE");
  if (has(t, W.pause)) return out("PAUSE");
  if (has(t, W.trim) && (seconds(t) != null || has(t, ["son", "last", "последн", "ilk", "first", "перв"]))) {
    const ms = seconds(t) ?? 1000;
    const start = has(t, [" ilk", "əvvəldən", "first", "начал", "перв"]);
    return out("DURATION", start ? { trim_start_ms: ms } : { trim_end_ms: ms });
  }
  if (has(t, W.pron)) return out("PRONUNCIATION", { target: has(t, ["son söz", "sonuncu söz", "last word", "последн"]) ? "last_word" : "line", natural: true });
  if (has(t, W.lips)) return out("LIPSYNC");
  if (has(t, W.faster)) return out("SPEED", { tempo: 1.05 });
  if (has(t, W.slower)) return out("SPEED", { tempo: 0.95 });
  if (has(t, W.emotion)) {
    const direction = has(t, W.less) && !has(t, W.more) ? "down" : "up";
    const emotion = has(t, ["əsəbi", "hirsli", "angry", "злее", "сердит"]) ? "angry" : has(t, ["sevincli", "happ", "радост"]) ? "happy"
      : has(t, ["kədərli", "sad", "грустн"]) ? "sad" : has(t, ["qorxu", "scared", "испуг"]) ? "scared" : "intensity";
    return out("EMOTION", { emotion, direction });
  }
  if (has(t, W.louder)) return out("VOLUME", { gain_db: 3 });
  if (has(t, W.quieter)) return out("VOLUME", { gain_db: -3 });
  if (has(t, W.noise)) return out("NOISE");
  if (has(t, W.sfx)) return out("SFX");
  if (has(t, W.voice)) {
    // A permanent character's voice identity is never replaced from free text: redo the delivery, keep the identity.
    if (ch?.scope === "PERMANENT") return out("VOICE", { identity_change: false });
    return out("VOICE", { identity_change: true });
  }
  if (has(t, W.natural)) return out("DELIVERY", { natural: true, language: "az" });
  if (has(t, W.camera)) return out("CAMERA");
  if (character_id && has(t, W.face)) return out("IDENTITY");
  if (has(t, W.visual)) return out("VISUAL");
  if (has(t, W.regen)) return out("FULL_REGEN", { method: "full_regen" });
  if (has(t, W.approve) && t.trim().split(" ").length <= 3) return out("APPROVE");
  return out("CUSTOM", { text }, false);
}
