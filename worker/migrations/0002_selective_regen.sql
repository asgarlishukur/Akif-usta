-- Selective regeneration, character identity management, scene versions (R-160..R-199).
-- Media binaries never live here: only R2 asset ids (assets.sha256 / r2_key).

-- Production mode: A = direct audio+video generation (default), B = audio-first (future, never auto-enabled).
ALTER TABLE productions ADD COLUMN mode TEXT NOT NULL DEFAULT 'A';

-- Character registry. PERMANENT rows mirror series/<id>/characters.yaml (canon); EPISODE rows are temporary
-- characters scoped to one production. Identity = appearance/voice references (asset ids) + description.
CREATE TABLE characters (
  id TEXT PRIMARY KEY,                  -- PERMANENT: canon code (e.g. from characters.yaml); EPISODE: <production>:<code>
  series_id TEXT NOT NULL,
  code TEXT NOT NULL,                   -- AKIF_USTA, CUSTOMER_01 ...
  scope TEXT NOT NULL CHECK (scope IN ('PERMANENT','EPISODE')),
  production_id TEXT,                   -- required for EPISODE
  display_name TEXT NOT NULL,
  aliases_json TEXT NOT NULL DEFAULT '[]',     -- names the user may type in Telegram (az/en/ru)
  canon_status TEXT NOT NULL DEFAULT 'PROPOSED', -- APPROVED | PROPOSED
  identity_json TEXT NOT NULL DEFAULT '{}',    -- height_cm, build, look, personality, speech
  visual_ref_status TEXT NOT NULL DEFAULT 'PENDING', -- APPROVED | PENDING
  voice_ref_status TEXT NOT NULL DEFAULT 'PENDING',  -- APPROVED | PENDING (never invented)
  visual_ref_asset_ids TEXT NOT NULL DEFAULT '[]',
  voice_ref_asset_ids TEXT NOT NULL DEFAULT '[]',
  identity_hash TEXT,                   -- for "do not reuse customers across unrelated episodes"
  promoted_to TEXT,                     -- EPISODE character promoted to PERMANENT (only with owner approval)
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  CHECK (scope = 'PERMANENT' OR production_id IS NOT NULL)
);
CREATE UNIQUE INDEX characters_code ON characters(series_id, code, COALESCE(production_id, ''));

-- Scene versions: EP01_SC03_V01 ... A version points to assets; an audio-only correction reuses the parent's
-- video asset id (no copy of the video bytes).
CREATE TABLE scene_versions (
  id TEXT PRIMARY KEY,                  -- EP01_SC03_V02
  scene_id TEXT NOT NULL,
  production_id TEXT,
  version_no INTEGER NOT NULL,
  parent_id TEXT,
  correction_id TEXT,
  label TEXT,                           -- "Original generation", "Seymur voice correction" ...
  video_asset_id TEXT,                  -- video stream source (may equal the parent's)
  audio_asset_id TEXT,                  -- full mixed audio of this version
  duration_ms INTEGER,
  mode TEXT NOT NULL DEFAULT 'A',
  provider TEXT, model TEXT, params_json TEXT,
  credits REAL NOT NULL DEFAULT 0, azn REAL NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','APPROVED','REJECTED')),
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  approved_at TEXT,
  UNIQUE (scene_id, version_no)
);

-- Which version is active per scene (restore = move this pointer, no generation cost).
CREATE TABLE scene_active (scene_id TEXT PRIMARY KEY, version_id TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));

-- Independent audio tracks of a version (stems). Present when Mode B or separation produced them.
CREATE TABLE version_tracks (
  version_id TEXT NOT NULL, track TEXT NOT NULL,  -- mixed | dialogue:<character_id> | ambience | sfx | music
  asset_id TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'native', -- native | separated | replacement | upload | mode_b
  PRIMARY KEY (version_id, track));

-- Dialogue transcript with character mapping and timestamps, per version.
CREATE TABLE dialogue_segments (
  version_id TEXT NOT NULL, idx INTEGER NOT NULL,
  character_id TEXT NOT NULL, start_ms INTEGER NOT NULL, end_ms INTEGER NOT NULL,
  text TEXT NOT NULL, emotion TEXT, language TEXT NOT NULL DEFAULT 'az',
  source TEXT NOT NULL DEFAULT 'native',          -- native | replacement | upload
  audio_asset_id TEXT,                            -- isolated take for this line, if any
  PRIMARY KEY (version_id, idx),
  CHECK (end_ms > start_ms));

-- Correction requests (one per user ask). Paid work inside a correction still goes through the Gateway.
CREATE TABLE corrections (
  id TEXT PRIMARY KEY,
  scene_id TEXT NOT NULL, base_version_id TEXT NOT NULL, result_version_id TEXT,
  kind TEXT NOT NULL,                   -- VOICE | DELIVERY | PRONUNCIATION | SPEED | EMOTION | VOLUME | NOISE | SFX | LIPSYNC | VISUAL | IDENTITY | CAMERA | DURATION | FULL_REGEN | CUSTOM | RESTORE
  character_id TEXT, segment_idx_json TEXT NOT NULL DEFAULT '[]',
  instruction TEXT, params_json TEXT NOT NULL DEFAULT '{}',
  plan_json TEXT NOT NULL,              -- chosen method + alternatives + cost comparison
  method TEXT NOT NULL,
  price_status TEXT NOT NULL CHECK (price_status IN ('FREE','KNOWN','UNKNOWN')),
  requires_paid INTEGER NOT NULL DEFAULT 0,
  est_azn REAL NOT NULL DEFAULT 0, est_credits REAL NOT NULL DEFAULT 0,
  approved_max_azn REAL, approved_max_credits REAL,
  state TEXT NOT NULL,                  -- AWAITING_APPROVAL | READY | RUNNING | REVIEW | DONE | BLOCKED | FAILED | CANCELLED | NEEDS_RECONCILIATION
  block_reason TEXT, op_id TEXT, attempts INTEGER NOT NULL DEFAULT 0, lease_until INTEGER,
  actor TEXT NOT NULL DEFAULT 'owner',
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));
CREATE INDEX corrections_scene ON corrections(scene_id, state);

-- Short tokens for Telegram callback_data (64-byte limit) and per-chat conversation state.
CREATE TABLE tg_tokens (token TEXT PRIMARY KEY, payload_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));
CREATE TABLE tg_outbox (id INTEGER PRIMARY KEY AUTOINCREMENT, chat_id TEXT NOT NULL, method TEXT NOT NULL,
  payload_json TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'PENDING', attempts INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));
CREATE TABLE tg_chat_state (chat_id TEXT PRIMARY KEY, state_json TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));

-- Approved assets are immutable: never overwritten, never deleted (CLAUDE.md §3).
CREATE TRIGGER assets_approved_immutable BEFORE UPDATE OF sha256, r2_key, kind ON assets
  WHEN OLD.status = 'APPROVED'
  BEGIN SELECT RAISE(ABORT, 'approved asset is immutable'); END;
CREATE TRIGGER assets_approved_nodelete BEFORE DELETE ON assets
  WHEN OLD.status = 'APPROVED'
  BEGIN SELECT RAISE(ABORT, 'approved asset cannot be deleted'); END;

-- Versions are append-only: their media pointers never change once created; approved versions are never rejected later.
CREATE TRIGGER scene_versions_media_immutable BEFORE UPDATE OF video_asset_id, audio_asset_id, parent_id, scene_id, version_no ON scene_versions
  BEGIN SELECT RAISE(ABORT, 'scene version media is immutable'); END;
CREATE TRIGGER scene_versions_approved_final BEFORE UPDATE OF status ON scene_versions
  WHEN OLD.status = 'APPROVED' AND NEW.status != 'APPROVED'
  BEGIN SELECT RAISE(ABORT, 'approved version stays approved'); END;
CREATE TRIGGER scene_versions_nodelete BEFORE DELETE ON scene_versions
  BEGIN SELECT RAISE(ABORT, 'scene versions are never deleted'); END;
