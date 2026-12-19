// Telegram delivery. Every outgoing call is first written to tg_outbox; a failed send never stops a workflow
// (R-105): the row stays PENDING and is retried by flushOutbox().
export interface TgEnv { DB: D1Database; TELEGRAM_BOT_TOKEN?: string }

export interface TgCall { method: string; payload: Record<string, unknown> }

export async function enqueue(env: TgEnv, chat_id: string, calls: TgCall[]) {
  const ids: number[] = [];
  for (const c of calls) {
    const r = await env.DB.prepare("INSERT INTO tg_outbox (chat_id, method, payload_json) VALUES (?, ?, ?)")
      .bind(chat_id, c.method, JSON.stringify({ chat_id, ...c.payload })).run();
    ids.push(Number(r.meta.last_row_id));
  }
  return ids;
}

async function sendOne(env: TgEnv, method: string, payload: string): Promise<boolean> {
  if (!env.TELEGRAM_BOT_TOKEN) return false;
  try {
    const r = await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/${method}`, {
      method: "POST", headers: { "content-type": "application/json" }, body: payload,
    });
    if (r.ok) return true;
    const body = await r.text();
    return body.includes("message is not modified"); // not an error (ARCHITECTURE §9)
  } catch {
    return false;
  }
}

export async function flushOutbox(env: TgEnv, limit = 20) {
  const rows = (await env.DB.prepare("SELECT id, method, payload_json FROM tg_outbox WHERE state='PENDING' AND attempts < 10 ORDER BY id LIMIT ?").bind(limit).all<any>()).results;
  let sent = 0;
  for (const r of rows) {
    const ok = await sendOne(env, r.method, r.payload_json);
    await env.DB.prepare("UPDATE tg_outbox SET state=?, attempts=attempts+1 WHERE id=?").bind(ok ? "SENT" : "PENDING", r.id).run();
    if (ok) sent++;
  }
  return { sent, pending: rows.length - sent };
}

export async function deliver(env: TgEnv, chat_id: string, calls: TgCall[]) {
  await enqueue(env, chat_id, calls);
  try { return await flushOutbox(env); } catch { return { sent: 0, pending: calls.length }; }
}
