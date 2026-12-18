import { loadBudget } from "./config";
import { verify } from "./hmac";
import * as gw from "./gateway";
import * as budget from "./budget";
import { decide } from "./approvals";

export interface Env {
  DB: D1Database;
  BUDGET_JSON: string;
  RUNNER_HMAC_KEY: string;
  TELEGRAM_WEBHOOK_SECRET?: string;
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
  "/api/assets/invalidate": async (env, b) => ({ stale: await gw.invalidateDownstream(env.DB, b.asset_id) }),
  "/api/budget/set": async (env, b) => { await budget.setBudget(env.DB, b.unit, b.scope_type, b.scope_id, b.planned ?? null, b.ratio ?? 1, b.hard_limit ?? null); return { ok: true }; },
  "/api/budget/fixed": (env, b) => budget.recordFixed(env.DB, loadBudget(env.BUDGET_JSON), b.key, b.month, b.amount),
  "/api/budget/reconcile": async (env, b) => { await budget.reconcile(env.DB, b.op_id, b.unit, b.actual, b.actor ?? "runner", b.reason ?? ""); return { ok: true }; },
  "/api/approvals/decide": (env, b) => decide(env.DB, { token: b.token, action: b.action, amount: b.amount, actor: b.actor ?? "owner" }),
};

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    if (req.method === "GET" && url.pathname === "/health") return json({ ok: true });

    if (url.pathname === "/telegram/webhook" && req.method === "POST") {
      // Phase 2: full bot. Telegram sends the secret we registered with setWebhook.
      if (!env.TELEGRAM_WEBHOOK_SECRET || req.headers.get("X-Telegram-Bot-Api-Secret-Token") !== env.TELEGRAM_WEBHOOK_SECRET) return json({ ok: false }, 401);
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
