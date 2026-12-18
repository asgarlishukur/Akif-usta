declare namespace Cloudflare {
  interface Env { DB: D1Database; BUDGET_JSON: string; RUNNER_HMAC_KEY: string; TEST_MIGRATIONS: import("cloudflare:test").D1Migration[]; }
}
