// Correction planner (R-165..R-178). Pure function: given what one scene version has and what the providers can
// verifiably do, list every correction method cheapest-first, mark what is impossible and why, and pick the
// cheapest acceptable one. Nothing here spends money; paid methods always need the owner's approval.
import { type RegenConfig, usable, videoRegenCredits } from "./config";

export const KINDS = ["VOICE", "DELIVERY", "PRONUNCIATION", "SPEED", "EMOTION", "VOLUME", "NOISE", "SFX", "LIPSYNC",
  "VISUAL", "IDENTITY", "CAMERA", "DURATION", "FULL_REGEN", "CUSTOM", "RESTORE"] as const;
export type CorrectionKind = typeof KINDS[number];

export interface Segment { idx: number; character_id: string; start_ms: number; end_ms: number; text: string; emotion?: string | null }

export interface PlanInput {
  kind: CorrectionKind;
  character?: { id: string; scope: "PERMANENT" | "EPISODE"; voice_ref_status: string; voice_ref_available?: boolean } | null;
  segment_idx: number[];                  // target lines (resolved by the caller)
  segments: Segment[];                    // all lines of the base version
  has_source_audio: boolean;
  has_video: boolean;
  tracks: string[];                       // mixed | dialogue:<character_id> | ambience | sfx | music
  duration_ms: number;
  params: {
    identity_change?: boolean;            // replace a voice IDENTITY (not just the delivery)
    identity_authorized?: boolean;        // owner explicitly authorised it for a permanent character
    upload?: boolean;                     // owner supplied a replacement recording
    tempo?: number;                       // SPEED: 1.05 = 5 % faster
    trim_end_ms?: number; trim_start_ms?: number;
    gain_db?: number;
    shot_ms?: number;                     // length of the affected shot inside the scene, if known
    method?: string;                      // owner explicitly picked this alternative
    shift_ms?: number;                    // LIPSYNC timing shift chosen by the owner
    sfx_asset_id?: string;                // SFX: effect to add
  };
  scene_cost: { credits: number; azn: number };
  remaining: { credits: number; azn_auto: number; azn_hard: number };
}

export type PriceStatus = "FREE" | "KNOWN" | "UNKNOWN";

export interface MethodOption {
  method: string;
  capability: string;
  paid: boolean;
  unit: "AZN" | "CREDIT" | null;
  est: number | null;                    // null = UNKNOWN
  price_status: PriceStatus;
  feasible: boolean;
  reason?: string;                       // why not feasible (code, translated in Telegram)
  quality_risk?: string;
  preserves: string[];                   // what stays untouched
  fallback?: boolean;                    // never auto-chosen: only when the owner picks it explicitly
}

export interface Plan {
  kind: CorrectionKind;
  chosen: MethodOption | null;
  options: MethodOption[];
  blocked_reason: string | null;
  notes: string[];
  scene_cost: { credits: number; azn: number };
  full_regen: { credits: number | null; price_status: PriceStatus };
  savings_credits: number | null;
  remaining: PlanInput["remaining"];
  requires_paid: boolean;
}

const VOICE_LIKE: CorrectionKind[] = ["VOICE", "DELIVERY", "PRONUNCIATION", "EMOTION"];

function overlaps(a: Segment, b: Segment) { return a.start_ms < b.end_ms && b.start_ms < a.end_ms; }

function free(method: string, capability: string, preserves: string[], extra: Partial<MethodOption> = {}): MethodOption {
  return { method, capability, paid: false, unit: null, est: 0, price_status: "FREE", feasible: true, preserves, ...extra };
}

function paidCap(cfg: RegenConfig, method: string, capability: string, preserves: string[]): MethodOption {
  const cap = cfg.capabilities[capability];
  const status = cap?.status ?? "UNAVAILABLE";
  const price = cap?.price ?? null;
  return {
    // a paid capability without a declared unit is priced in AZN (never silently unbudgeted)
    method, capability, paid: true, unit: cap?.unit ?? "AZN", est: price, price_status: price == null ? "UNKNOWN" : "KNOWN",
    feasible: status === "VERIFIED", reason: status === "VERIFIED" ? undefined : status === "UNVERIFIED" ? "capability_unverified" : "provider_missing",
    preserves,
  };
}

function videoRegen(cfg: RegenConfig, method: "shot_regen" | "full_regen", seconds: number): MethodOption {
  const credits = videoRegenCredits(cfg, seconds);
  return {
    method, capability: "higgsfield_video", paid: true, unit: "CREDIT", est: credits, price_status: credits == null ? "UNKNOWN" : "KNOWN",
    feasible: usable(cfg, "higgsfield_video"), reason: usable(cfg, "higgsfield_video") ? undefined : "provider_missing",
    preserves: method === "shot_regen" ? ["other_shots", "approved_versions"] : ["approved_versions"],
  };
}

export function plan(cfg: RegenConfig, q: PlanInput): Plan {
  const notes: string[] = [];
  const options: MethodOption[] = [];
  const sec = q.duration_ms / 1000;
  const fullRegen = videoRegen(cfg, "full_regen", sec);
  const shotSec = (q.params.shot_ms ?? q.duration_ms) / 1000;
  const targets = q.segments.filter(s => q.segment_idx.includes(s.idx));
  const others = q.segments.filter(s => !q.segment_idx.includes(s.idx));
  const overlapping = targets.some(t => others.some(o => o.character_id !== t.character_id && overlaps(t, o)));
  const stem = q.character ? q.tracks.includes(`dialogue:${q.character.id}`) : false;
  const keepAll = ["video", "other_dialogue", "ambience", "sfx", "music"];

  // Can we swap one character's lines locally (video untouched)?
  let localBlock: string | undefined;
  let localRisk: string | undefined;
  if (!q.has_source_audio) localBlock = "source_audio_unavailable";
  else if (!q.has_video) localBlock = "source_video_unavailable";
  else if (q.character && !targets.length) localBlock = "no_dialogue_for_character";
  else if (overlapping && !stem) localBlock = "overlapping_dialogue";
  else if (!stem) {
    if (usable(cfg, "separation_demucs")) localRisk = "separated_stem";
    else localRisk = "room_tone_fill";   // mixed track only: the line's slot is muted and refilled with room tone
  }
  const local = (method: string, extra: Partial<MethodOption> = {}) =>
    free(method, "local_ffmpeg", keepAll,
      { feasible: !localBlock, reason: localBlock, quality_risk: localRisk, ...extra });

  const permanentIdentity = q.character?.scope === "PERMANENT" && q.params.identity_change;
  if (permanentIdentity && !q.params.identity_authorized) notes.push("permanent_identity_needs_authorization");
  // A synthesized voice needs an APPROVED reference whose file actually exists in storage.
  const voiceRefIssue = q.character?.scope !== "PERMANENT" ? undefined
    : q.character.voice_ref_status !== "APPROVED" ? "voice_reference_pending"
    : !q.character.voice_ref_available ? "voice_reference_file_missing" : undefined;
  if (voiceRefIssue) notes.push(voiceRefIssue);
  if (overlapping) notes.push("overlapping_dialogue");
  if (localRisk === "room_tone_fill") notes.push("mixed_track_only");

  const newTakeOptions = () => {
    // 1) owner recording (free), 2) audio provider, 3) Higgsfield audio-only (unverified), 4) shot, 5) full scene.
    const upload = local("replace_segment_upload");
    if (!q.params.upload) { upload.feasible = false; upload.reason = upload.reason ?? "needs_owner_recording"; }
    options.push(upload);
    // Generated takes still have to be spliced into the scene: same local limits + an available voice reference.
    for (const [m, cap] of [["replace_segment_tts", "audio_tts"], ["higgsfield_audio_only", "higgsfield_audio_only"]]) {
      const o = paidCap(cfg, m, cap, keepAll);
      if (o.feasible && localBlock) { o.feasible = false; o.reason = localBlock; }
      if (o.feasible && voiceRefIssue) { o.feasible = false; o.reason = voiceRefIssue; }
      options.push(o);
    }
    // Never replace approved video just because a voice is wrong: video regeneration is offered, not chosen.
    options.push({ ...videoRegen(cfg, "shot_regen", shotSec), fallback: true });
    options.push({ ...fullRegen, fallback: true });
  };

  switch (q.kind) {
    case "VOICE": case "DELIVERY": case "PRONUNCIATION": case "EMOTION":
      if (permanentIdentity && !q.params.identity_authorized) break; // nothing allowed until authorised
      newTakeOptions();
      break;
    case "SPEED": {
      const tempo = q.params.tempo ?? 1;
      const small = Math.abs(tempo - 1) <= cfg.limits.max_tempo_change + 1e-9;
      const o = local("segment_tempo");
      if (!small) { o.feasible = false; o.reason = o.reason ?? "tempo_change_too_large"; }
      options.push(o);
      newTakeOptions();
      break;
    }
    case "VOLUME":
      options.push(free("gain", "local_ffmpeg", ["video", "other_dialogue"], { feasible: q.has_source_audio, reason: q.has_source_audio ? undefined : "source_audio_unavailable",
        quality_risk: q.character && !stem ? "segment_gain_affects_ambience" : undefined }));
      break;
    case "NOISE":
      options.push(free("denoise", "local_ffmpeg", ["video"], { feasible: q.has_source_audio, reason: q.has_source_audio ? undefined : "source_audio_unavailable" }));
      break;
    case "SFX":
      options.push(free("sfx_mix", "local_ffmpeg", ["video", "dialogue"], {
        feasible: q.has_source_audio && !!q.params.sfx_asset_id,
        reason: !q.has_source_audio ? "source_audio_unavailable" : !q.params.sfx_asset_id ? "needs_sfx_file" : undefined }));
      break;
    case "LIPSYNC":
      {
        // Only the owner can see the mouth: a shift needs an amount chosen from the preview (no video analysis yet).
        const o = local("timing_shift");
        if (o.feasible && !q.params.shift_ms) { o.feasible = false; o.reason = "needs_shift_amount"; }
        options.push(o);
      }
      options.push(paidCap(cfg, "lipsync_local", "lipsync_local", ["audio", "other_shots"]));
      options.push({ ...videoRegen(cfg, "shot_regen", shotSec), fallback: true });
      options.push({ ...fullRegen, fallback: true });
      break;
    case "DURATION":
      options.push(free("trim", "local_ffmpeg", ["content_inside_range"], { feasible: q.has_video, reason: q.has_video ? undefined : "source_video_unavailable" }));
      notes.push("trim_reencodes_video_edges");
      break;
    case "VISUAL": case "IDENTITY": case "CAMERA":
      options.push(paidCap(cfg, "local_video_edit", "higgsfield_local_edit", ["audio", "other_shots"]));
      options.push(videoRegen(cfg, "shot_regen", shotSec));
      options.push({ ...fullRegen, fallback: true });
      notes.push("video_regen_replaces_native_audio_keep_approved_audio_if_timing_matches");
      break;
    case "FULL_REGEN":
      options.push(fullRegen);
      break;
    case "RESTORE":
      options.push(free("restore_version", "local", ["all_versions"]));
      break;
    case "CUSTOM":
      break;
  }

  // Cheapest technically acceptable: free first, then known prices ascending, unknown last.
  const rank = (o: MethodOption) => (o.price_status === "FREE" ? 0 : o.price_status === "KNOWN" ? 1 + (o.est ?? 0) : 1e9);
  const feasible = options.filter(o => o.feasible).sort((a, b) => rank(a) - rank(b));
  let chosen: MethodOption | null;
  let blocked: string | null = null;
  if (q.params.method) {
    chosen = feasible.find(o => o.method === q.params.method) ?? null;
    if (!chosen) blocked = options.find(o => o.method === q.params.method)?.reason ?? "method_not_available";
  } else {
    chosen = feasible.find(o => !o.fallback) ?? null;
  }
  if (!chosen && !blocked) {
    const voiceLike = VOICE_LIKE.includes(q.kind) || q.kind === "SPEED";
    blocked = permanentIdentity && !q.params.identity_authorized ? "permanent_identity_needs_authorization"
      : q.kind === "CUSTOM" ? "needs_interpretation"
      : localBlock && (voiceLike || q.kind === "LIPSYNC") ? localBlock
      : voiceLike ? "audio_provider_missing"
      : q.kind === "LIPSYNC" ? "lipsync_provider_missing"
      : options.find(o => o.reason)?.reason ?? "no_method";
  }
  // Budget pre-check (the Gateway enforces it again at execution time).
  if (chosen?.paid && chosen.est != null) {
    const room = chosen.unit === "CREDIT" ? q.remaining.credits : q.remaining.azn_hard;
    if (chosen.est > room + 1e-9) { blocked = "budget_exceeded"; notes.push("budget_exceeded"); chosen = null; }
  }
  const est = chosen?.est ?? null;
  const savings = fullRegen.est != null && est != null && (chosen?.unit === "CREDIT" || !chosen?.paid) ? fullRegen.est - est : null;
  return {
    kind: q.kind, chosen, options, blocked_reason: blocked, notes,
    scene_cost: q.scene_cost, full_regen: { credits: fullRegen.est, price_status: fullRegen.price_status },
    savings_credits: savings, remaining: q.remaining, requires_paid: !!chosen?.paid,
  };
}

export const isVoiceLike = (k: CorrectionKind) => VOICE_LIKE.includes(k);
