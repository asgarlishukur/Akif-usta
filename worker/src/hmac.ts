// Runner -> Worker requests are signed: X-Ts (unix seconds) and X-Sig = hex(HMAC-SHA256(key, ts + "." + body)).
const enc = new TextEncoder();

async function key(secret: string) {
  return crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign", "verify"]);
}

export async function sign(secret: string, ts: string, body: string): Promise<string> {
  const sig = await crypto.subtle.sign("HMAC", await key(secret), enc.encode(`${ts}.${body}`));
  return [...new Uint8Array(sig)].map(b => b.toString(16).padStart(2, "0")).join("");
}

export async function verify(secret: string, ts: string | null, sig: string | null, body: string, maxSkewSec = 300): Promise<boolean> {
  if (!secret || !ts || !sig || !/^[0-9a-f]{64}$/.test(sig)) return false;
  const t = Number(ts);
  if (!Number.isFinite(t) || Math.abs(Date.now() / 1000 - t) > maxSkewSec) return false;
  const bytes = new Uint8Array(sig.match(/../g)!.map(h => parseInt(h, 16)));
  return crypto.subtle.verify("HMAC", await key(secret), bytes, enc.encode(`${ts}.${body}`));
}
