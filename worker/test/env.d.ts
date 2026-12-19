declare namespace Cloudflare {
  interface Env { DB: D1Database; BUDGET_JSON: string; REGEN_JSON: string; OWNER_CHAT_ID: string; RUNNER_HMAC_KEY: string; TEST_MIGRATIONS: import("cloudflare:test").D1Migration[]; }
}
