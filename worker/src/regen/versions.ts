// Scene version management (R-182..R-185): EP01_SC03_V01, _V02 ... Versions are append-only, media pointers are
// immutable (DB triggers), restoring = moving the active pointer (no generation, no cost).
export interface TrackIn { track: string; asset_id: string; source?: string }
export interface SegmentIn { idx: number; character_id: string; start_ms: number; end_ms: number; text: string; emotion?: string | null; language?: string; source?: string; audio_asset_id?: string | null }

export interface NewVersion {
  scene_id: string;                 // e.g. EP01_SC03 (version ids are derived from it)
  production_id?: string | null;
  parent_id?: string | null;
  correction_id?: string | null;
  label?: string;
  video_asset_id?: string | null;   // omitted for a correction = parent's video (no copy)
  audio_asset_id?: string | null;
  duration_ms?: number | null;
  mode?: "A" | "B";
  provider?: string | null; model?: string | null; params?: unknown;
  credits?: number; azn?: number;
  tracks?: TrackIn[];
  segments?: SegmentIn[];           // omitted for a correction = parent's segments
}

const pad = (n: number) => String(n).padStart(2, "0");

export async function getVersion(db: D1Database, id: string) {
  return db.prepare("SELECT * FROM scene_versions WHERE id=?").bind(id).first<any>();
}

export async function activeVersion(db: D1Database, scene_id: string) {
  return db.prepare("SELECT v.* FROM scene_active a JOIN scene_versions v ON v.id=a.version_id WHERE a.scene_id=?").bind(scene_id).first<any>();
}

export async function segmentsOf(db: D1Database, version_id: string) {
  return (await db.prepare("SELECT * FROM dialogue_segments WHERE version_id=? ORDER BY idx").bind(version_id).all<any>()).results;
}

export async function tracksOf(db: D1Database, version_id: string) {
  return (await db.prepare("SELECT * FROM version_tracks WHERE version_id=?").bind(version_id).all<any>()).results;
}

/** An asset is available unless it was purged from storage (P-03 cleanup) or never recorded. */
export async function assetAvailable(db: D1Database, asset_id: string | null | undefined) {
  if (!asset_id) return false;
  const a = await db.prepare("SELECT status FROM assets WHERE id=?").bind(asset_id).first<{ status: string }>();
  return !!a && a.status !== "PURGED";
}

export async function createVersion(db: D1Database, v: NewVersion, actor = "runner") {
  const parent = v.parent_id ? await getVersion(db, v.parent_id) : null;
  if (v.parent_id && !parent) throw new Error("unknown parent version");
  const video = v.video_asset_id !== undefined ? v.video_asset_id : parent?.video_asset_id ?? null;
  const segments = v.segments ?? (parent ? (await segmentsOf(db, parent.id)) : []);
  const tracks = v.tracks ?? [];
  if (!tracks.length && parent && v.audio_asset_id === undefined) {
    // audio untouched: carry the parent's stems over
    for (const t of await tracksOf(db, parent.id)) tracks.push({ track: t.track, asset_id: t.asset_id, source: t.source });
  }
  for (let attempt = 0; attempt < 3; attempt++) {
    const n = ((await db.prepare("SELECT MAX(version_no) AS m FROM scene_versions WHERE scene_id=?").bind(v.scene_id).first<{ m: number | null }>())?.m ?? 0) + 1;
    const id = `${v.scene_id}_V${pad(n)}`;
    const stmts: D1PreparedStatement[] = [
      db.prepare(`INSERT INTO scene_versions (id, scene_id, production_id, version_no, parent_id, correction_id, label, video_asset_id, audio_asset_id,
          duration_ms, mode, provider, model, params_json, credits, azn) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)`)
        .bind(id, v.scene_id, v.production_id ?? parent?.production_id ?? null, n, v.parent_id ?? null, v.correction_id ?? null, v.label ?? null,
          video, v.audio_asset_id !== undefined ? v.audio_asset_id : parent?.audio_asset_id ?? null,
          v.duration_ms ?? parent?.duration_ms ?? null, v.mode ?? parent?.mode ?? "A", v.provider ?? null, v.model ?? null,
          JSON.stringify(v.params ?? null), v.credits ?? 0, v.azn ?? 0),
      ...tracks.map(t => db.prepare("INSERT INTO version_tracks (version_id, track, asset_id, source) VALUES (?,?,?,?)").bind(id, t.track, t.asset_id, t.source ?? "native")),
      ...segments.map((s: SegmentIn) => db.prepare(`INSERT INTO dialogue_segments (version_id, idx, character_id, start_ms, end_ms, text, emotion, language, source, audio_asset_id)
          VALUES (?,?,?,?,?,?,?,?,?,?)`).bind(id, s.idx, s.character_id, s.start_ms, s.end_ms, s.text, s.emotion ?? null, s.language ?? "az", s.source ?? "native", s.audio_asset_id ?? null)),
      // the first version of a scene becomes active; corrections become active only when approved
      db.prepare("INSERT OR IGNORE INTO scene_active (scene_id, version_id) VALUES (?, ?)").bind(v.scene_id, id),
      db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, 'version:create', ?)").bind(actor, JSON.stringify({ id, parent: v.parent_id ?? null, correction: v.correction_id ?? null })),
    ];
    try {
      await db.batch(stmts);
      return id;
    } catch (e: any) {
      if (!String(e?.message ?? e).includes("UNIQUE") || attempt === 2) throw e; // parallel create: take the next number
    }
  }
  throw new Error("unreachable");
}

export async function approveVersion(db: D1Database, id: string, actor: string) {
  const v = await getVersion(db, id);
  if (!v) throw new Error("unknown version");
  if (v.status === "REJECTED") return { ok: false, reason: "rejected" };
  // The version's media become APPROVED assets: from now on immutable and undeletable (DB triggers).
  const media = [v.video_asset_id, v.audio_asset_id, ...(await tracksOf(db, id)).map((t: any) => t.asset_id)].filter(Boolean) as string[];
  await db.batch([
    ...media.map(a => db.prepare("UPDATE assets SET status='APPROVED', approved_at=COALESCE(approved_at, strftime('%Y-%m-%dT%H:%M:%SZ','now')) WHERE id=? AND status IN ('DRAFT','STALE')").bind(a)),
    db.prepare("UPDATE scene_versions SET status='APPROVED', approved_at=COALESCE(approved_at, strftime('%Y-%m-%dT%H:%M:%SZ','now')) WHERE id=?").bind(id),
    db.prepare(`INSERT INTO scene_active (scene_id, version_id) VALUES (?, ?) ON CONFLICT(scene_id) DO UPDATE SET version_id=excluded.version_id, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')`).bind(v.scene_id, id),
    db.prepare("UPDATE corrections SET state='DONE', updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE result_version_id=? AND state='REVIEW'").bind(id),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, 'version:approve', ?)").bind(actor, JSON.stringify({ id })),
  ]);
  return { ok: true };
}

export async function rejectVersion(db: D1Database, id: string, actor: string) {
  const r = await db.prepare("UPDATE scene_versions SET status='REJECTED' WHERE id=? AND status='DRAFT'").bind(id).run();
  if (r.meta.changes !== 1) return { ok: false, reason: "not_draft" };
  await db.batch([
    db.prepare("UPDATE corrections SET state='CANCELLED' WHERE result_version_id=? AND state='REVIEW'").bind(id),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES (?, 'version:reject', ?)").bind(actor, JSON.stringify({ id })),
  ]);
  return { ok: true };
}

/** Restore any earlier version whose media still exists. Free: only the active pointer moves. */
export async function restoreVersion(db: D1Database, scene_id: string, target_id: string | null, actor: string) {
  let target = target_id ? await getVersion(db, target_id) : null;
  if (!target_id) {
    const act = await activeVersion(db, scene_id);
    if (!act?.parent_id) return { ok: false, reason: "no_previous_version" };
    target = await getVersion(db, act.parent_id);
  }
  if (!target || target.scene_id !== scene_id) return { ok: false, reason: "unknown_version" };
  if (target.status === "REJECTED") return { ok: false, reason: "rejected" };
  for (const a of [target.video_asset_id, target.audio_asset_id]) {
    if (a && !(await assetAvailable(db, a))) return { ok: false, reason: "media_unavailable" };
  }
  const before = await activeVersion(db, scene_id);
  await db.batch([
    db.prepare(`INSERT INTO scene_active (scene_id, version_id) VALUES (?, ?) ON CONFLICT(scene_id) DO UPDATE SET version_id=excluded.version_id, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')`).bind(scene_id, target.id),
    db.prepare("INSERT INTO audit_log (actor, action, before_json, after_json) VALUES (?, 'version:restore', ?, ?)")
      .bind(actor, JSON.stringify({ active: before?.id ?? null }), JSON.stringify({ active: target.id })),
  ]);
  return { ok: true, version_id: target.id, cost: 0 };
}

export async function history(db: D1Database, scene_id: string) {
  const rows = (await db.prepare("SELECT id, version_no, parent_id, correction_id, label, status, credits, azn, provider, model, created_at FROM scene_versions WHERE scene_id=? ORDER BY version_no").bind(scene_id).all<any>()).results;
  const act = await db.prepare("SELECT version_id FROM scene_active WHERE scene_id=?").bind(scene_id).first<{ version_id: string }>();
  return rows.map(r => ({ ...r, active: r.id === act?.version_id }));
}

/** Total spent on a scene across all its versions. */
export async function sceneCost(db: D1Database, scene_id: string) {
  const r = await db.prepare("SELECT COALESCE(SUM(credits),0) AS c, COALESCE(SUM(azn),0) AS a FROM scene_versions WHERE scene_id=?").bind(scene_id).first<{ c: number; a: number }>();
  return { credits: r?.c ?? 0, azn: r?.a ?? 0 };
}
