// One pinned, live production status message per production (R-100..R-106, R-240). It is edited in place
// (no new messages, no notification sound). Telegram failures never stop work: dirty=1 is retried later (R-105).
import type { BudgetConfig } from "../config";
import { USED } from "../budget";
import { btn, type Keyboard } from "../telegram/cards";

const ICON: Record<string, string> = { DONE: "✅", RUNNING: "🔄", PENDING: "⚪", WAITING_HUMAN: "⏳", FAILED: "❌", CANCELLED: "✖️", SKIPPED: "➖" };
const STATE_AZ: Record<string, string> = {
  PLANNED: "⚪ Planlaşdırılıb", RUNNING: "🔄 Davam edir", PAUSED_HUMAN: "⏸️ Dayandırılıb", PAUSED_BUDGET_APPROVAL: "⚠️ Büdcə/kredit təsdiqi gözlənilir",
  WAITING_HUMAN: "⏳ Sizin addımınız gözlənilir", FAILED: "❌ Xəta", DONE: "✅ Tamamlandı", CANCELLED: "✖️ Ləğv edildi",
};
const n = (x: number | null | undefined, d = 2) => (x == null ? "—" : String(Math.round(x * 10 ** d) / 10 ** d).replace(".", ","));

function bakuTime(d = new Date()) {
  return new Date(d.getTime() + 4 * 3600 * 1000).toISOString().slice(5, 16).replace("T", " ").replace("-", ".");
}

async function sumLedger(db: D1Database, unit: string, where: string, args: unknown[]) {
  const r = await db.prepare(`SELECT
      COALESCE(SUM(CASE WHEN state IN ('RESERVED','UNCERTAIN') THEN reserved ELSE 0 END),0) AS reserved,
      COALESCE(SUM(CASE WHEN state='COMMITTED' THEN actual ELSE 0 END),0) AS actual,
      COALESCE(SUM(CASE WHEN state='COMMITTED' AND source='manual_failed' THEN actual ELSE 0 END),0) AS failed,
      ${USED} AS used FROM ledger WHERE unit=? AND ${where}`).bind(unit, ...args).first<any>();
  return r ?? { reserved: 0, actual: 0, failed: 0, used: 0 };
}

export async function renderStatus(db: D1Database, cfg: BudgetConfig, production_id: string, month: string) {
  const p = await db.prepare("SELECT * FROM productions WHERE id=?").bind(production_id).first<any>();
  if (!p) throw new Error("unknown production");
  const series = await db.prepare("SELECT name FROM series WHERE id=?").bind(p.series_id).first<{ name: string }>();
  const steps = (await db.prepare("SELECT name, state, needs_human FROM steps WHERE production_id=? ORDER BY ord").bind(production_id).all<any>()).results;
  const scenes = (await db.prepare(`SELECT s.id, s.state, a.version_id, v.status AS vstatus FROM scenes s
      LEFT JOIN scene_active a ON a.scene_id=s.id LEFT JOIN scene_versions v ON v.id=a.version_id WHERE s.production_id=? ORDER BY s.idx`).bind(production_id).all<any>()).results;
  const est = await db.prepare("SELECT COALESCE(SUM(est_azn),0) AS azn, COALESCE(SUM(est_credits),0) AS cr FROM operations WHERE production_id=? AND state!='CANCELLED'").bind(production_id).first<any>();
  const azn = await sumLedger(db, "AZN", "production_id=?", [production_id]);
  const cr = await sumLedger(db, "CREDIT", "production_id=?", [production_id]);
  const promo = await sumLedger(db, "PROMO_CREDIT", "production_id=?", [production_id]);
  const mAzn = await sumLedger(db, "AZN", "month=?", [month]);
  const mCr = await sumLedger(db, "CREDIT", "month=?", [month]);
  const pending = await db.prepare(`SELECT COUNT(*) AS n FROM approvals a LEFT JOIN operations o ON o.op_id=a.op_id
      WHERE a.state='PENDING' AND (o.production_id=? OR a.kind!='budget')`).bind(production_id).first<{ n: number }>();
  const failedOps = await db.prepare("SELECT COUNT(*) AS n FROM operations WHERE production_id=? AND state IN ('FAILED','NEEDS_RECONCILIATION')").bind(production_id).first<{ n: number }>();

  const done = scenes.filter((s: any) => s.vstatus === "APPROVED").length;
  const current = scenes.find((s: any) => s.vstatus !== "APPROVED");
  const stepNow = steps.find((s: any) => s.state !== "DONE" && s.state !== "SKIPPED");
  const L = [
    `🎬 ${series?.name ?? p.series_id} · ${p.id}${p.title ? ` · «${p.title}»` : ""}`,
    `Vəziyyət: ${STATE_AZ[p.state] ?? p.state}`,
    `Mərhələ: ${stepNow ? `${ICON[stepNow.needs_human && stepNow.state === "PENDING" ? "WAITING_HUMAN" : stepNow.state] ?? "⚪"} ${stepNow.name}` : "—"}`,
    `Səhnələr: ${done}/${scenes.length} təsdiqlənib${current ? ` · indi: ${current.id}` : ""}`,
  ];
  if (scenes.length) L.push(scenes.map((s: any) => (s.vstatus === "APPROVED" ? "✅" : s.version_id ? "🔄" : "⚪")).join(""));
  L.push("",
    `💳 Kredit: plan ${n(est?.cr, 0)} · faktiki ${n(cr.actual, 0)} · rezerv ${n(cr.reserved, 0)}${cr.failed ? ` · uğursuz ${n(cr.failed, 0)}` : ""}${promo.actual ? ` · promo ${n(promo.actual, 0)}` : ""}`,
    `💰 AZN: plan ${n(est?.azn)} · faktiki ${n(azn.actual)}`,
    `Ay üzrə qalan: ${n(cfg.month_hard - mAzn.used)} AZN (sərt limit ${n(cfg.month_hard, 0)}) · ${n(cfg.credits_month - mCr.used, 0)} kredit`,
  );
  if ((pending?.n ?? 0) > 0) L.push(`⏳ Sizin təsdiqinizi gözləyən: ${pending!.n}`);
  if ((failedOps?.n ?? 0) > 0) L.push(`❌ Uğursuz əməliyyat: ${failedOps!.n}`);
  if (p.last_error) L.push(`Son xəta: ${String(p.last_error).slice(0, 120)}`);
  if (p.state === "DONE") L.push("", "🏁 Yekun: bütün səhnələr təsdiqlənib.");
  L.push("", `Yeniləndi: ${bakuTime()} (Bakı)`);
  return { text: L.join("\n"), production: p };
}

export async function statusKeyboard(db: D1Database, p: any): Promise<Keyboard> {
  if (p.state === "DONE" || p.state === "CANCELLED") return [[await btn(db, "📜 Tarixçə", { a: "phist", p: p.id })]];
  const paused = String(p.state).startsWith("PAUSED");
  return [
    [await btn(db, paused ? "▶️ Davam" : "⏸ Pauza", { a: paused ? "presume" : "ppause", p: p.id }), await btn(db, "🔁 Təkrar", { a: "pretry", p: p.id })],
    [await btn(db, "🎬 Səhnələr", { a: "pscenes", p: p.id }), await btn(db, "⚠️ Xətalar", { a: "perr", p: p.id }), await btn(db, "📜 Tarixçə", { a: "phist", p: p.id })],
    [await btn(db, "✖️ Ləğv et", { a: "pcancelq", p: p.id })],
  ];
}

async function tg(token: string | undefined, method: string, payload: unknown): Promise<any> {
  if (!token) return null;
  try {
    const r = await fetch(`https://api.telegram.org/bot${token}/${method}`, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(payload) });
    const j: any = await r.json().catch(() => null);
    if (j?.ok) return j.result ?? true;
    if (String(j?.description ?? "").includes("message is not modified")) return true;
    return null;
  } catch { return null; }
}

/** Creates (send + pin silently) or edits the one status message. Returns what happened; never throws. */
export async function syncStatus(env: { DB: D1Database; TELEGRAM_BOT_TOKEN?: string; OWNER_CHAT_ID?: string }, cfg: BudgetConfig, production_id: string, month: string) {
  const db = env.DB;
  try {
    const chat = env.OWNER_CHAT_ID;
    if (!chat) return { ok: false, reason: "no_owner_chat" };
    const { text, production } = await renderStatus(db, cfg, production_id, month);
    const hash = await sha(text.replace(/Yeniləndi: .*$/m, "") + production.state);
    const row = await db.prepare("SELECT * FROM status_messages WHERE production_id=?").bind(production_id).first<any>();
    if (row && row.last_hash === hash && !row.dirty) return { ok: true, unchanged: true };
    await db.prepare(`INSERT INTO status_messages (production_id, chat_id, dirty) VALUES (?, ?, 1)
      ON CONFLICT(production_id) DO UPDATE SET dirty=1`).bind(production_id, chat).run();
    const keyboard = await statusKeyboard(db, production);
    const markup = { inline_keyboard: keyboard };
    if (row?.message_id) {
      const ok = await tg(env.TELEGRAM_BOT_TOKEN, "editMessageText", { chat_id: chat, message_id: row.message_id, text, reply_markup: markup });
      if (!ok) return { ok: false, reason: "telegram_unavailable" };
      await db.prepare(`UPDATE status_messages SET last_hash=?, dirty=0, last_synced_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE production_id=?`).bind(hash, production_id).run();
      return { ok: true, edited: true };
    }
    const sent = await tg(env.TELEGRAM_BOT_TOKEN, "sendMessage", { chat_id: chat, text, reply_markup: markup, disable_notification: true });
    if (!sent?.message_id) return { ok: false, reason: "telegram_unavailable" };
    // Only one pinned status message: unpin the older ones first.
    const old = (await db.prepare("SELECT production_id, message_id FROM status_messages WHERE pinned=1 AND production_id!=?").bind(production_id).all<any>()).results;
    for (const o of old) {
      if (await tg(env.TELEGRAM_BOT_TOKEN, "unpinChatMessage", { chat_id: chat, message_id: o.message_id })) {
        await db.prepare("UPDATE status_messages SET pinned=0 WHERE production_id=?").bind(o.production_id).run();
      }
    }
    const pinned = await tg(env.TELEGRAM_BOT_TOKEN, "pinChatMessage", { chat_id: chat, message_id: sent.message_id, disable_notification: true });
    await db.prepare(`UPDATE status_messages SET message_id=?, pinned=?, last_hash=?, dirty=0, last_synced_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE production_id=?`)
      .bind(sent.message_id, pinned ? 1 : 0, hash, production_id).run();
    return { ok: true, created: true, pinned: !!pinned };
  } catch (e: any) {
    try { await db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES ('telegram', 'status:error', ?)").bind(JSON.stringify({ production_id, error: String(e?.message ?? e).slice(0, 200) })).run(); } catch { /* never throw */ }
    return { ok: false, reason: "error" };
  }
}

/** Re-syncs every status message that could not be delivered before (called by the runner/cron). */
export async function syncDirty(env: { DB: D1Database; TELEGRAM_BOT_TOKEN?: string; OWNER_CHAT_ID?: string }, cfg: BudgetConfig, month: string) {
  const rows = (await env.DB.prepare("SELECT production_id FROM status_messages WHERE dirty=1").all<any>()).results;
  const out = [];
  for (const r of rows) out.push(await syncStatus(env, cfg, r.production_id, month));
  return out;
}

async function sha(s: string) {
  const d = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(d)].map(b => b.toString(16).padStart(2, "0")).join("").slice(0, 32);
}
