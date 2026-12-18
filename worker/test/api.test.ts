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

describe("signature compatibility with the Python runner", () => {
  it("matches the shared test vector", async () => {
    expect(await sign("k", "1700000000", '{"a":1}')).toBe("1b6ad1bc9bf48c52ce01939866d5877c6cc4e87ddad27e16673cb8c4964394a3");
  });
});
