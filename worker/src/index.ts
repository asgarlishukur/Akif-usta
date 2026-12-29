import { loadBudget } from "./config";
import { verify } from "./hmac";
import * as gw from "./gateway";
import * as budget from "./budget";
import { decide } from "./approvals";
import { loadRegen } from "./regen/config";
import * as ver from "./regen/versions";
import * as chars from "./regen/characters";
import * as corr from "./regen/corrections";
import { handleUpdate, sendBudgetCard, sendSceneCard } from "./telegram/bot";
import { syncDirty, syncStatus } from "./control/status";
import * as prod from "./control/production";
import { reservePackage } from "./control/intake";
import * as pub from "./control/publish";
import { flushOutbox } from "./telegram/send";

export interface Env {
  DB: D1Database;
  BUDGET_JSON: string;
  REGEN_JSON: string;
  RUNNER_HMAC_KEY: string;
  TELEGRAM_WEBHOOK_SECRET?: string;
  TELEGRAM_BOT_TOKEN?: string;
  OWNER_CHAT_ID?: string;
}

/** Constant-time string comparison (no early exit on the first differing byte). */
function safeEqual(a: string, b: string) {
  const x = new TextEncoder().encode(a), y = new TextEncoder().encode(b);
  let diff = x.length ^ y.length;
  for (let i = 0; i < Math.max(x.length, y.length); i++) diff |= (x[i] ?? 0) ^ (y[i] ?? 0);
  return diff === 0;
}

const json = (data: unknown, status = 200) => new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });

type Handler = (env: Env, body: any) => Promise<unknown>;

// Internal API used by the Job Runner (GitHub Actions). The only way to write to the database.
const api: Record<string, Handler> = {
  "/api/ops/begin": (env, b) => gw.begin(env.DB, loadBudget(env.BUDGET_JSON), b),
  "/api/ops/submitting": async (env, b) => ({ ok: await gw.submitting(env.DB, b.op_id, b.lease_sec) }),
  "/api/ops/submitted": async (env, b) => ({ ok: await gw.submitted(env.DB, b.op_id, b.provider_request_id) }),
  "/api/ops/succeed": async (env, b) => ({ ok: await gw.succeed(env.DB, b.op_id, b.result_asset_id ?? null, b.actual ?? {}, b.source) }),
  "/api/ops/fail": async (env, b) => { await gw.fail(env.DB, b.op_id, String(b.error ?? ""), b.charged); return { ok: true }; },
  "/api/ops/recover": (env) => gw.recover(env.DB),
  "/api/ops/allow-regen": async (env, b) => { await gw.allowRegen(env.DB, b.op_id, b.actor ?? "owner"); return { ok: true }; },
  "/api/assets/register": async (env, b) => {
    // Content-addressed: the same bytes are registered once. Existing rows are never overwritten.
    // The runner can only register DRAFT assets; APPROVED comes from the owner's approval (approveVersion).
    if (!/^[0-9a-f]{64}$/.test(String(b.sha256 ?? ""))) throw new Error("bad sha256");
    if (!/^[A-Za-z0-9_-]{1,80}$/.test(String(b.id ?? ""))) throw new Error("bad asset id");
    await env.DB.prepare("INSERT OR IGNORE INTO assets (id, sha256, r2_key, kind, entity_type, entity_id, status) VALUES (?,?,?,?,?,?, 'DRAFT')")
      .bind(b.id, b.sha256, b.r2_key, b.kind, b.entity_type ?? null, b.entity_id ?? null).run();
    return { ok: true, id: b.id };
  },
  "/api/assets/invalidate": async (env, b) => ({ stale: await gw.invalidateDownstream(env.DB, b.asset_id) }),
  "/api/budget/set": async (env, b) => { await budget.setBudget(env.DB, b.unit, b.scope_type, b.scope_id, b.planned ?? null, b.ratio ?? 1, b.hard_limit ?? null); return { ok: true }; },
  "/api/budget/fixed": (env, b) => budget.recordFixed(env.DB, loadBudget(env.BUDGET_JSON), b.key, b.month, b.amount),
  "/api/budget/reconcile": async (env, b) => { await budget.reconcile(env.DB, b.op_id, b.unit, b.actual, b.actor ?? "runner", b.reason ?? ""); return { ok: true }; },
  "/api/approvals/decide": (env, b) => decide(env.DB, { token: b.token, action: b.action, amount: b.amount, actor: b.actor ?? "owner" }),

  // Characters (R-160..R-164)
  "/api/characters/sync": (env, b) => chars.syncPermanent(env.DB, b.series_id, b.characters ?? []),
  "/api/characters/temporary": (env, b) => chars.createTemporary(env.DB, b.series_id, b.character),
  "/api/characters/temporary-refs": (env, b) => chars.setTemporaryRefs(env.DB, b.id, b.kind, b.asset_ids ?? []),
  "/api/characters/in-version": (env, b) => chars.charactersInVersion(env.DB, b.version_id),
  "/api/characters/request-promotion": async (env, b) => ({ token: await chars.requestPromotion(env.DB, b.character_id) }),

  // Scene versions (R-182..R-185)
  "/api/versions/create": async (env, b) => {
    // Mode B (audio-first) is prepared but never activated by code (R-191).
    if (b.mode === "B" && !loadRegen(env.REGEN_JSON).mode_b_enabled) throw new Error("mode B is disabled");
    return { version_id: await ver.createVersion(env.DB, b, b.actor ?? "runner") };
  },
  "/api/versions/get": async (env, b) => ({ version: await ver.getVersion(env.DB, b.version_id), segments: await ver.segmentsOf(env.DB, b.version_id), tracks: await ver.tracksOf(env.DB, b.version_id) }),
  "/api/versions/history": (env, b) => ver.history(env.DB, b.scene_id),
  "/api/versions/restore": (env, b) => ver.restoreVersion(env.DB, b.scene_id, b.version_id ?? null, b.actor ?? "owner"),

  // Corrections (R-165..R-189)
  "/api/corrections/request": (env, b) => corr.requestCorrection(env.DB, loadBudget(env.BUDGET_JSON), loadRegen(env.REGEN_JSON), b),
  "/api/corrections/ready": async (env) => (await env.DB.prepare("SELECT id FROM corrections WHERE state='READY' ORDER BY created_at").all()).results,
  "/api/corrections/claim": (env, b) => corr.claimCorrection(env.DB, b.id, b.lease_sec),
  "/api/corrections/complete": (env, b) => corr.completeCorrection(env.DB, b.id, b.version ?? {}),
  "/api/corrections/fail": async (env, b) => { await corr.failCorrection(env.DB, b.id, String(b.error ?? ""), !!b.blocked); return { ok: true }; },
  "/api/corrections/recover": (env) => corr.recoverCorrections(env.DB),

  // Telegram (runner-triggered cards; the bot itself lives behind the webhook)
  "/api/telegram/scene-card": (env, b) => sendSceneCard(env, b.version_id, { preview_url: b.preview_url ?? null }),
  "/api/telegram/flush": (env) => flushOutbox(env),
  "/api/telegram/status": (env, b) => syncStatus(env, loadBudget(env.BUDGET_JSON), b.production_id, b.month ?? new Date().toISOString().slice(0, 7)),
  "/api/telegram/status-dirty": (env, b) => syncDirty(env, loadBudget(env.BUDGET_JSON), b.month ?? new Date().toISOString().slice(0, 7)),
  "/api/telegram/budget-card": (env, b) => sendBudgetCard(env, b.token),

  // Production control (R-241)
  "/api/production/fail-step": async (env, b) => { await prod.failStep(env.DB, b.production_id, b.step_id, String(b.error ?? "")); return { ok: true }; },
  "/api/production/pause": (env, b) => prod.pauseProduction(env.DB, b.production_id, b.reason ?? "PAUSED_HUMAN", "runner"),
  "/api/production/package-reserve": (env, b) => reservePackage(env.DB, loadBudget(env.BUDGET_JSON), b),

  // Publishing (mock until YouTube is connected, R-295)
  "/api/publish/create": (env, b) => pub.createJob(env.DB, b),
  "/api/publish/claim": (env, b) => pub.claimJob(env.DB, b.id),
  "/api/publish/session": (env, b) => pub.saveSession(env.DB, b.id, b.upload_session),
  "/api/publish/result": (env, b) => pub.finishJob(env.DB, b.id, b),
};

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    if (req.method === "GET" && url.pathname === "/health") return json({ ok: true });

    if (url.pathname === "/telegram/webhook" && req.method === "POST") {
      // Phase 2: full bot. Telegram sends the secret we registered with setWebhook.
      if (!env.TELEGRAM_WEBHOOK_SECRET || !safeEqual(req.headers.get("X-Telegram-Bot-Api-Secret-Token") ?? "", env.TELEGRAM_WEBHOOK_SECRET)) return json({ ok: false }, 401);
      let update: unknown = null;
      try { update = await req.json(); } catch { return json({ ok: true }); }
      await handleUpdate(env, update);   // never throws; always 200 so Telegram does not re-deliver
      return json({ ok: true });
    }

    const handler = api[url.pathname];
    if (!handler || req.method !== "POST") return json({ error: "not found" }, 404);
    const body = await req.text();
    if (!(await verify(env.RUNNER_HMAC_KEY, req.headers.get("X-Ts"), req.headers.get("X-Sig"), body))) return json({ error: "unauthorized" }, 401);
    try {
      return json(await handler(env, body ? JSON.parse(body) : {}));
    } catch (e: any) {
      return json({ error: String(e?.message ?? e) }, 400);
    }
  },
} satisfies ExportedHandler<Env>;
