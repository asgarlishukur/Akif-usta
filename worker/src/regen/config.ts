// Selective regeneration config (config/regen.yaml -> REGEN_JSON at deploy). Facts only: an UNVERIFIED
// capability is never used automatically, a null price is UNKNOWN and needs an owner-approved ceiling.
export type CapStatus = "VERIFIED" | "UNVERIFIED" | "UNAVAILABLE";

export interface Capability {
  status: CapStatus;
  paid: boolean;
  unit?: "AZN" | "CREDIT";
  price?: number | null;
  model?: string;
  observed?: { seconds: number; credits: number; aspect?: string; resolution?: string; date?: string };
}

export interface RegenConfig {
  mode_b_enabled: boolean;
  capabilities: Record<string, Capability>;
  limits: { max_tempo_change: number; timing_tolerance_ms: number; duration_fit_ms: number; crossfade_ms: number; loudness_match_db: number };
}

export function loadRegen(json: string | undefined): RegenConfig {
  if (!json) throw new Error("REGEN_JSON missing");
  const c = JSON.parse(json) as RegenConfig;
  if (c.mode_b_enabled !== false && c.mode_b_enabled !== true) throw new Error("regen config: mode_b_enabled");
  if (!c.capabilities?.local_ffmpeg) throw new Error("regen config: local_ffmpeg capability missing");
  for (const [k, v] of Object.entries(c.capabilities)) {
    if (!["VERIFIED", "UNVERIFIED", "UNAVAILABLE"].includes(v.status)) throw new Error(`regen config: bad status for ${k}`);
    if (v.paid && v.status === "VERIFIED" && k !== "higgsfield_video" && !v.unit) throw new Error(`regen config: paid capability ${k} needs a unit`);
  }
  return c;
}

export const usable = (c: RegenConfig, cap: string) => c.capabilities[cap]?.status === "VERIFIED";

/** Max credits for regenerating `seconds` of video with the observed Higgsfield benchmark (rounded up per generation). */
export function videoRegenCredits(c: RegenConfig, seconds: number): number | null {
  const v = c.capabilities.higgsfield_video;
  if (!v || v.status !== "VERIFIED" || !v.observed) return null;
  const gens = Math.max(1, Math.ceil(seconds / v.observed.seconds));
  return gens * v.observed.credits;
}
