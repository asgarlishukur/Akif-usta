-- Telegram Control Center (PROJECT_SPEC R-240..R-244), footage intake and credit tracking (R-280), publishing (R-295).

-- State versions: a button is valid only while the state it was drawn for is unchanged (R-243).
CREATE TABLE state_versions (key TEXT PRIMARY KEY, ver INTEGER NOT NULL DEFAULT 0);
ALTER TABLE tg_tokens ADD COLUMN state_key TEXT;
ALTER TABLE tg_tokens ADD COLUMN state_ver INTEGER;
ALTER TABLE tg_tokens ADD COLUMN once INTEGER NOT NULL DEFAULT 0;
ALTER TABLE tg_tokens ADD COLUMN used_at TEXT;

CREATE TRIGGER sv_scene_version_ins AFTER INSERT ON scene_versions BEGIN
  INSERT INTO state_versions (key, ver) VALUES ('scene:' || NEW.scene_id, 1) ON CONFLICT(key) DO UPDATE SET ver = ver + 1; END;
CREATE TRIGGER sv_scene_version_upd AFTER UPDATE OF status ON scene_versions BEGIN
  INSERT INTO state_versions (key, ver) VALUES ('scene:' || NEW.scene_id, 1) ON CONFLICT(key) DO UPDATE SET ver = ver + 1; END;
CREATE TRIGGER sv_scene_active_ins AFTER INSERT ON scene_active BEGIN
  INSERT INTO state_versions (key, ver) VALUES ('scene:' || NEW.scene_id, 1) ON CONFLICT(key) DO UPDATE SET ver = ver + 1; END;
CREATE TRIGGER sv_scene_active_upd AFTER UPDATE ON scene_active BEGIN
  INSERT INTO state_versions (key, ver) VALUES ('scene:' || NEW.scene_id, 1) ON CONFLICT(key) DO UPDATE SET ver = ver + 1; END;
CREATE TRIGGER sv_correction AFTER UPDATE OF state ON corrections BEGIN
  INSERT INTO state_versions (key, ver) VALUES ('corr:' || NEW.id, 1) ON CONFLICT(key) DO UPDATE SET ver = ver + 1; END;
CREATE TRIGGER sv_production AFTER UPDATE OF state ON productions BEGIN
  INSERT INTO state_versions (key, ver) VALUES ('prod:' || NEW.id, 1) ON CONFLICT(key) DO UPDATE SET ver = ver + 1; END;
CREATE TRIGGER sv_approval AFTER UPDATE OF state ON approvals BEGIN
  INSERT INTO state_versions (key, ver) VALUES ('appr:' || NEW.token, 1) ON CONFLICT(key) DO UPDATE SET ver = ver + 1; END;

-- Telegram retries a webhook update until it gets 200: the same update is processed once (R-244).
CREATE TABLE tg_updates (update_id INTEGER PRIMARY KEY, at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));

-- Production control
ALTER TABLE productions ADD COLUMN prev_state TEXT;
ALTER TABLE productions ADD COLUMN current_step TEXT;
ALTER TABLE productions ADD COLUMN last_error TEXT;
ALTER TABLE steps ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0;
ALTER TABLE steps ADD COLUMN error TEXT;
ALTER TABLE steps ADD COLUMN op_id TEXT;
ALTER TABLE status_messages ADD COLUMN pinned INTEGER NOT NULL DEFAULT 0;

-- Higgsfield clips the owner sends to the bot (manual generation, D-48). file_unique_id stops duplicates.
CREATE TABLE footage_receipts (
  id TEXT PRIMARY KEY, production_id TEXT, scene_id TEXT NOT NULL,
  tg_file_id TEXT NOT NULL, tg_file_unique_id TEXT NOT NULL UNIQUE,
  size_bytes INTEGER, duration_s REAL, width INTEGER, height INTEGER, mime TEXT,
  state TEXT NOT NULL DEFAULT 'RECEIVED',   -- RECEIVED | TOO_BIG_FOR_BOT | DOWNLOADED | REJECTED | ACCEPTED
  credits REAL, credit_kind TEXT,           -- paid | promo | failed_paid
  note TEXT, created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));

-- Telegram file ids let the bot show previews again without storage or downloads.
ALTER TABLE assets ADD COLUMN tg_file_id TEXT;

-- Publishing jobs (mock until the owner connects YouTube). One job per file+platform: no duplicate uploads.
CREATE TABLE publish_jobs (
  id TEXT PRIMARY KEY, production_id TEXT NOT NULL, platform TEXT NOT NULL, format TEXT NOT NULL,
  file_sha256 TEXT NOT NULL, privacy TEXT NOT NULL DEFAULT 'private', metadata_json TEXT,
  state TEXT NOT NULL DEFAULT 'READY',      -- READY | UPLOADING | UPLOADED_PRIVATE | WAITING_FOR_MANUAL_PUBLICATION | PUBLISHED_PUBLIC | SCHEDULED | PUBLISH_FAILED
  upload_session TEXT, external_id TEXT, attempts INTEGER NOT NULL DEFAULT 0, error TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')), updated_at TEXT,
  UNIQUE (platform, file_sha256));
