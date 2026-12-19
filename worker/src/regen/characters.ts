// Character identity management (R-160..R-164). Permanent characters mirror the canon
// (series/<id>/characters.yaml); temporary characters are episode-scoped and never become permanent
// without the owner's explicit approval. No character names live in code: they come from series data.
import { newToken } from "../approvals";

export interface PermanentIn {
  code: string; display_name: string; aliases?: string[]; canon_status: string;
  identity: Record<string, unknown>; visual_ref_status?: string; voice_ref_status?: string;
  visual_ref_asset_ids?: string[]; voice_ref_asset_ids?: string[];
}

export interface TemporaryIn {
  production_id: string; code: string; display_name: string; aliases?: string[];
  identity: Record<string, unknown>;            // age, gender, look, clothing, voice timbre, occupation ...
  visual_ref_asset_ids?: string[]; voice_ref_asset_ids?: string[];
}

async function sha(s: string) {
  const h = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(h)].slice(0, 16).map(b => b.toString(16).padStart(2, "0")).join("");
}

const canonicalIdentity = (i: Record<string, unknown>) => JSON.stringify(Object.keys(i).sort().map(k => [k, String(i[k]).trim().toLowerCase()]));

/** Sync from canon. A voice/visual reference is APPROVED only if canon says so; otherwise it stays PENDING. */
export async function syncPermanent(db: D1Database, series_id: string, list: PermanentIn[]) {
  const stmts = list.map(c => db.prepare(`INSERT INTO characters (id, series_id, code, scope, display_name, aliases_json, canon_status, identity_json,
        visual_ref_status, voice_ref_status, visual_ref_asset_ids, voice_ref_asset_ids)
      VALUES (?,?,?, 'PERMANENT', ?,?,?,?,?,?,?,?)
      ON CONFLICT(id) DO UPDATE SET display_name=excluded.display_name, aliases_json=excluded.aliases_json, canon_status=excluded.canon_status,
        identity_json=excluded.identity_json, visual_ref_status=excluded.visual_ref_status, voice_ref_status=excluded.voice_ref_status,
        visual_ref_asset_ids=excluded.visual_ref_asset_ids, voice_ref_asset_ids=excluded.voice_ref_asset_ids`)
    .bind(c.code, series_id, c.code, c.display_name, JSON.stringify(c.aliases ?? []), c.canon_status, JSON.stringify(c.identity),
      c.visual_ref_status ?? "PENDING", c.voice_ref_status ?? "PENDING", JSON.stringify(c.visual_ref_asset_ids ?? []), JSON.stringify(c.voice_ref_asset_ids ?? [])));
  if (stmts.length) await db.batch(stmts);
  return { synced: stmts.length };
}

/** Creates (or returns) an episode-scoped temporary character. Warns when the same identity was used in another episode. */
export async function createTemporary(db: D1Database, series_id: string, t: TemporaryIn) {
  const id = `${t.production_id}:${t.code}`;
  const hash = await sha(canonicalIdentity(t.identity));
  await db.prepare(`INSERT OR IGNORE INTO characters (id, series_id, code, scope, production_id, display_name, aliases_json, canon_status, identity_json,
        visual_ref_status, voice_ref_status, visual_ref_asset_ids, voice_ref_asset_ids, identity_hash)
      VALUES (?,?,?, 'EPISODE', ?,?,?, 'EPISODE_ONLY', ?, ?, ?, ?, ?, ?)`)
    .bind(id, series_id, t.code, t.production_id, t.display_name, JSON.stringify(t.aliases ?? []), JSON.stringify(t.identity),
      t.visual_ref_asset_ids?.length ? "APPROVED" : "PENDING", t.voice_ref_asset_ids?.length ? "APPROVED" : "PENDING",
      JSON.stringify(t.visual_ref_asset_ids ?? []), JSON.stringify(t.voice_ref_asset_ids ?? []), hash).run();
  const reused = (await db.prepare("SELECT production_id FROM characters WHERE identity_hash=? AND scope='EPISODE' AND production_id != ?")
    .bind(hash, t.production_id).all<{ production_id: string }>()).results.map(r => r.production_id);
  return { id, reused_in: reused };
}

/** Episode-scoped identity references are locked for the whole episode once set. */
export async function setTemporaryRefs(db: D1Database, id: string, kind: "visual" | "voice", asset_ids: string[]) {
  const col = kind === "visual" ? "visual_ref" : "voice_ref";
  const r = await db.prepare(`UPDATE characters SET ${col}_asset_ids=?, ${col}_status='APPROVED' WHERE id=? AND scope='EPISODE' AND ${col}_status='PENDING'`)
    .bind(JSON.stringify(asset_ids), id).run();
  return { ok: r.meta.changes === 1, reason: r.meta.changes === 1 ? undefined : "already_locked_or_unknown" };
}

export async function getCharacter(db: D1Database, id: string) {
  return db.prepare("SELECT * FROM characters WHERE id=?").bind(id).first<any>();
}

/** Characters present in a version: everyone with a line plus extra ids listed in params.characters. */
export async function charactersInVersion(db: D1Database, version_id: string) {
  const v = await db.prepare("SELECT params_json FROM scene_versions WHERE id=?").bind(version_id).first<{ params_json: string }>();
  const extra: string[] = (() => { try { return JSON.parse(v?.params_json || "null")?.characters ?? []; } catch { return []; } })();
  const speaking = (await db.prepare("SELECT DISTINCT character_id FROM dialogue_segments WHERE version_id=?").bind(version_id).all<{ character_id: string }>()).results.map(r => r.character_id);
  const ids = [...new Set([...speaking, ...extra])];
  if (!ids.length) return [];
  const rows = (await db.prepare(`SELECT * FROM characters WHERE id IN (${ids.map(() => "?").join(",")})`).bind(...ids).all<any>()).results;
  const order = new Map(ids.map((id, i) => [id, i]));
  return rows.sort((a, b) => (order.get(a.id)! - order.get(b.id)!)).map(r => ({ ...r, speaks: speaking.includes(r.id) }));
}

/** Promotion of a temporary character needs a one-time owner decision (R-163). */
export async function requestPromotion(db: D1Database, character_id: string) {
  const c = await getCharacter(db, character_id);
  if (!c || c.scope !== "EPISODE") throw new Error("only temporary characters can be promoted");
  const open = await db.prepare("SELECT token FROM approvals WHERE kind='promote_character' AND scope_id=? AND state='PENDING'").bind(character_id).first<{ token: string }>();
  if (open) return open.token;
  const token = newToken();
  await db.prepare("INSERT INTO approvals (token, kind, scope_type, scope_id, details_json) VALUES (?, 'promote_character', 'character', ?, ?)")
    .bind(token, character_id, JSON.stringify({ code: c.code })).run();
  return token;
}

export async function decidePromotion(db: D1Database, token: string, approve: boolean, actor: string, new_code?: string) {
  const a = await db.prepare("SELECT * FROM approvals WHERE token=? AND kind='promote_character'").bind(token).first<any>();
  if (!a) throw new Error("unknown approval");
  if (a.state !== "PENDING") return { ok: false, reason: `already ${a.state}` };
  const c = await getCharacter(db, a.scope_id);
  const stmts: D1PreparedStatement[] = [
    db.prepare("UPDATE approvals SET state=?, used_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE token=? AND state='PENDING'").bind(approve ? "USED" : "DECIDED", token),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, ?, ?)").bind(actor, approve ? "character:promote" : "character:promote_rejected", JSON.stringify({ id: c.id })),
  ];
  let permanent_id: string | null = null;
  if (approve) {
    permanent_id = new_code ?? c.code;
    // Canon status stays PROPOSED until the canon files are updated and confirmed (CLAUDE.md §4a).
    stmts.push(db.prepare(`INSERT INTO characters (id, series_id, code, scope, display_name, aliases_json, canon_status, identity_json,
          visual_ref_status, voice_ref_status, visual_ref_asset_ids, voice_ref_asset_ids, identity_hash)
        VALUES (?,?,?, 'PERMANENT', ?,?, 'PROPOSED', ?,?,?,?,?,?)`)
      .bind(permanent_id, c.series_id, permanent_id, c.display_name, c.aliases_json, c.identity_json, c.visual_ref_status, c.voice_ref_status,
        c.visual_ref_asset_ids, c.voice_ref_asset_ids, c.identity_hash));
    stmts.push(db.prepare("UPDATE characters SET promoted_to=? WHERE id=?").bind(permanent_id, c.id));
  }
  await db.batch(stmts);
  return { ok: true, permanent_id };
}
