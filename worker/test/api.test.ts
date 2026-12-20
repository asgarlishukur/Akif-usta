import { describe, expect, it } from "vitest";
import { SELF } from "cloudflare:test";
import { sign } from "../src/hmac";

async function call(path: string, body: unknown, key = "test-key", ts = String(Math.floor(Date.now() / 1000))) {
  const b = JSON.stringify(body);
  return SELF.fetch(`https://w${path}`, { method: "POST", body: b, headers: { "X-Ts": ts, "X-Sig": await sign(key, ts, b) } });
}

describe("internal API", () => {
  it("rejects unsigned, wrongly signed and replayed requests", async () => {
    expect((await SELF.fetch("https://w/api/ops/recover", { method: "POST", body: "{}" })).status).toBe(401);
    expect((await call("/api/ops/recover", {}, "wrong")).status).toBe(401);
    expect((await call("/api/ops/recover", {}, "test-key", String(Math.floor(Date.now() / 1000) - 3600))).status).toBe(401);
    expect((await call("/api/ops/recover", {})).status).toBe(200);
  });
  it("telegram webhook requires the secret token", async () => {
    expect((await SELF.fetch("https://w/telegram/webhook", { method: "POST", body: "{}" })).status).toBe(401);
    expect((await SELF.fetch("https://w/telegram/webhook", { method: "POST", body: "{}", headers: { "X-Telegram-Bot-Api-Secret-Token": "tg-secret" } })).status).toBe(200);
  });
});

describe("selective regeneration API", () => {
  it("the runner can only register DRAFT assets", async () => {
    const sha = "a".repeat(64);
    expect((await call("/api/assets/register", { id: "a_x", sha256: sha, r2_key: "media/x.wav", kind: "audio", status: "APPROVED" })).status).toBe(200);
    const { env } = await import("cloudflare:test");
    expect((await (env as any).DB.prepare("SELECT status FROM assets WHERE id='a_x'").first()).status).toBe("DRAFT");
    expect((await call("/api/assets/register", { id: "a_y", sha256: "nope", r2_key: "k", kind: "audio" })).status).toBe(400);
  });
  it("refuses audio-first (Mode B) versions while mode_b_enabled is false", async () => {
    const r = await call("/api/versions/create", { scene_id: "EP09_SCB", mode: "B" });
    expect(r.status).toBe(400);
    expect(((await r.json()) as any).error).toContain("mode B");
  });
  it("REGEN_JSON in wrangler.toml never enables Mode B or a paid audio provider", async () => {
    const { env } = await import("cloudflare:test");
    const c = JSON.parse((env as any).REGEN_JSON);
    expect(c.mode_b_enabled).toBe(false);
    for (const k of ["audio_tts", "lipsync_local", "higgsfield_audio_only", "higgsfield_speaker_replace", "higgsfield_local_edit"]) expect(c.capabilities[k].status).not.toBe("VERIFIED");
  });
});

describe("signature compatibility with the Python runner", () => {
  it("matches the shared test vector", async () => {
    expect(await sign("k", "1700000000", '{"a":1}')).toBe("1b6ad1bc9bf48c52ce01939866d5877c6cc4e87ddad27e16673cb8c4964394a3");
  });
});
