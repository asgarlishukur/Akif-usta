import { beforeEach } from "vitest";
import { applyD1Migrations, env } from "cloudflare:test";
await applyD1Migrations(env.DB, (env as any).TEST_MIGRATIONS);

// Each test starts from an empty database.
const TABLES = ["ledger", "budgets", "operations", "approvals", "audit_log", "assets", "asset_deps", "status_messages", "productions", "steps", "scenes", "publications", "infra_usage"];
beforeEach(async () => {
  await env.DB.batch(TABLES.map(t => env.DB.prepare(`DELETE FROM ${t}`)));
});
