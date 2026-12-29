import { beforeEach } from "vitest";
import { applyD1Migrations, env } from "cloudflare:test";
await applyD1Migrations(env.DB, (env as any).TEST_MIGRATIONS);

// Each test starts from an empty database. Approved assets and scene versions can never be deleted (DB triggers),
// so tests that create them use unique ids.
const TABLES = ["ledger", "budgets", "operations", "approvals", "audit_log", "assets", "asset_deps", "status_messages", "productions", "steps", "scenes", "publications", "infra_usage",
  "characters", "scene_active", "version_tracks", "dialogue_segments", "corrections", "tg_tokens", "tg_outbox", "tg_chat_state",
  "state_versions", "tg_updates", "footage_receipts", "publish_jobs", "series"];
beforeEach(async () => {
  await env.DB.batch(TABLES.map(t => env.DB.prepare(t === "assets" ? "DELETE FROM assets WHERE status != 'APPROVED'" : `DELETE FROM ${t}`)));
});
