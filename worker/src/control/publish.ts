// Publishing jobs (R-130..R-133, R-295). Private by default; public only with an explicit owner approval and
// auto_public stays false (CLAUDE.md §2.3). One job per platform + file hash: no duplicate uploads.
// The runner does the upload (mock now, YouTube later) and reports back; a crashed upload resumes its session.

export async function createJob(db: D1Database, b: { production_id: string; platform: string; format: string; file_sha256: string; metadata?: unknown; privacy?: string }) {
  if (!/^[0-9a-f]{64}$/.test(b.file_sha256 ?? "")) throw new Error("bad sha256");
  if (b.privacy && b.privacy !== "private") throw new Error("only private uploads are created; public needs the owner's approval later");
  const existing = await db.prepare("SELECT * FROM publish_jobs WHERE platform=? AND file_sha256=?").bind(b.platform, b.file_sha256).first<any>();
  if (existing) return { ok: true, duplicate: true, job: existing };
  const id = `${b.production_id}_${b.platform}_${b.format}_${b.file_sha256.slice(0, 8)}`;
  await db.batch([
    db.prepare("INSERT INTO publish_jobs (id, production_id, platform, format, file_sha256, metadata_json) VALUES (?,?,?,?,?,?)")
      .bind(id, b.production_id, b.platform, b.format, b.file_sha256, JSON.stringify(b.metadata ?? {})),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES ('runner', 'publish:create', ?)").bind(JSON.stringify({ id, production_id: b.production_id })),
  ]);
  return { ok: true, duplicate: false, job: await db.prepare("SELECT * FROM publish_jobs WHERE id=?").bind(id).first<any>() };
}

/** READY or a crashed UPLOADING job (resumable) can be claimed; finished jobs never upload again. */
export async function claimJob(db: D1Database, id: string) {
  const r = await db.prepare(`UPDATE publish_jobs SET state='UPLOADING', attempts=attempts+1, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now')
    WHERE id=? AND state IN ('READY','UPLOADING','PUBLISH_FAILED') AND attempts < 5`).bind(id).run();
  const job = await db.prepare("SELECT * FROM publish_jobs WHERE id=?").bind(id).first<any>();
  return { ok: r.meta.changes > 0, job };
}

export async function saveSession(db: D1Database, id: string, upload_session: string) {
  await db.prepare("UPDATE publish_jobs SET upload_session=? WHERE id=? AND state='UPLOADING'").bind(upload_session, id).run();
  return { ok: true };
}

export async function finishJob(db: D1Database, id: string, b: { ok: boolean; external_id?: string; error?: string }) {
  const state = b.ok ? "WAITING_FOR_MANUAL_PUBLICATION" : "PUBLISH_FAILED";   // private upload is never reported as public
  await db.batch([
    db.prepare(`UPDATE publish_jobs SET state=?, external_id=COALESCE(?, external_id), error=?, updated_at=strftime('%Y-%m-%dT%H:%M:%SZ','now') WHERE id=? AND state='UPLOADING'`)
      .bind(state, b.external_id ?? null, b.ok ? null : String(b.error ?? "").slice(0, 300), id),
    db.prepare("INSERT INTO audit_log (actor, action, after_json) VALUES ('runner', 'publish:result', ?)").bind(JSON.stringify({ id, state })),
  ]);
  return { ok: true, state };
}
