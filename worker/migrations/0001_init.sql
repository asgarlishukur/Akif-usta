-- Core schema. Every write goes through the Control Worker (single writer).
CREATE TABLE series (id TEXT PRIMARY KEY, name TEXT NOT NULL, config_json TEXT NOT NULL DEFAULT '{}');

CREATE TABLE productions (
  id TEXT PRIMARY KEY, series_id TEXT NOT NULL, season_id TEXT, week_id TEXT, kind TEXT NOT NULL,
  title TEXT, target_sec INTEGER, state TEXT NOT NULL DEFAULT 'PLANNED',
  started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')), finished_at TEXT);

CREATE TABLE steps (
  id TEXT PRIMARY KEY, production_id TEXT NOT NULL, name TEXT NOT NULL, ord INTEGER NOT NULL,
  state TEXT NOT NULL DEFAULT 'PENDING', needs_human INTEGER NOT NULL DEFAULT 0);

CREATE TABLE scenes (
  id TEXT PRIMARY KEY, production_id TEXT NOT NULL, idx INTEGER NOT NULL, shot_plan_json TEXT,
  start_state_json TEXT, end_state_json TEXT, reframe_json TEXT, state TEXT NOT NULL DEFAULT 'PENDING');

CREATE TABLE operations (
  op_id TEXT PRIMARY KEY, idem_key TEXT NOT NULL UNIQUE, kind TEXT NOT NULL,
  production_id TEXT, step_id TEXT, scene_id TEXT, week_id TEXT, month TEXT NOT NULL,
  provider TEXT, model TEXT, params_json TEXT,
  est_azn REAL NOT NULL DEFAULT 0, est_credits REAL NOT NULL DEFAULT 0,
  provider_request_id TEXT, state TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
  result_asset_id TEXT, error TEXT, lease_until INTEGER,
  regen_allowed INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));
CREATE INDEX ops_state ON operations(state);

CREATE TABLE assets (
  id TEXT PRIMARY KEY, sha256 TEXT NOT NULL UNIQUE, r2_key TEXT NOT NULL, kind TEXT NOT NULL,
  entity_type TEXT, entity_id TEXT, version INTEGER NOT NULL DEFAULT 1,
  status TEXT NOT NULL DEFAULT 'DRAFT', approved_at TEXT);
CREATE TABLE asset_deps (child_id TEXT NOT NULL, parent_id TEXT NOT NULL, PRIMARY KEY (child_id, parent_id));

-- Budgets: unit AZN or CREDIT. scope_type: step|scene|production|week|month|month_variable|project
-- limit used for auto-approval = planned*ratio (or hard_limit when planned is NULL), plus approved_extra.
CREATE TABLE budgets (
  unit TEXT NOT NULL, scope_type TEXT NOT NULL, scope_id TEXT NOT NULL,
  planned REAL, ratio REAL NOT NULL DEFAULT 1.3, hard_limit REAL, approved_extra REAL NOT NULL DEFAULT 0,
  PRIMARY KEY (unit, scope_type, scope_id));

-- Ledger rows carry every scope id so one statement can check all levels atomically.
CREATE TABLE ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT, op_id TEXT, unit TEXT NOT NULL, fixed INTEGER NOT NULL DEFAULT 0,
  production_id TEXT, step_id TEXT, scene_id TEXT, week_id TEXT, month TEXT NOT NULL,
  state TEXT NOT NULL, reserved REAL NOT NULL DEFAULT 0, actual REAL,
  source TEXT NOT NULL DEFAULT 'estimate', note TEXT,
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')), settled_at TEXT);
CREATE INDEX ledger_month ON ledger(unit, month);
CREATE INDEX ledger_step ON ledger(unit, step_id);
CREATE INDEX ledger_prod ON ledger(unit, production_id);
CREATE INDEX ledger_week ON ledger(unit, week_id);
CREATE UNIQUE INDEX ledger_op_unit ON ledger(op_id, unit) WHERE op_id IS NOT NULL;

CREATE TABLE approvals (
  id INTEGER PRIMARY KEY AUTOINCREMENT, token TEXT NOT NULL UNIQUE, kind TEXT NOT NULL,
  op_id TEXT, unit TEXT, scope_type TEXT, scope_id TEXT, amount REAL, details_json TEXT,
  state TEXT NOT NULL DEFAULT 'PENDING',
  created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')), used_at TEXT);

CREATE TABLE audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
  actor TEXT NOT NULL, action TEXT NOT NULL, before_json TEXT, after_json TEXT, reason TEXT);

CREATE TABLE status_messages (
  production_id TEXT PRIMARY KEY, chat_id TEXT, message_id INTEGER, last_hash TEXT,
  dirty INTEGER NOT NULL DEFAULT 1, last_synced_at TEXT);

CREATE TABLE publications (
  id TEXT PRIMARY KEY, production_id TEXT NOT NULL, platform TEXT NOT NULL, format TEXT NOT NULL,
  external_id TEXT, state TEXT NOT NULL DEFAULT 'READY', url TEXT, updated_at TEXT);

CREATE TABLE titles_history (series_id TEXT NOT NULL, title TEXT NOT NULL, used_at TEXT NOT NULL);
CREATE TABLE infra_usage (month TEXT NOT NULL, kind TEXT NOT NULL, value REAL NOT NULL DEFAULT 0, PRIMARY KEY (month, kind));
