-- Inicializační schéma pro chores-rewards MVP
-- Spouští se automaticky při prvním startu aplikace

CREATE TABLE IF NOT EXISTS children (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    active        INTEGER NOT NULL DEFAULT 1,
    payout_method TEXT    NOT NULL DEFAULT 'voucher',  -- 'voucher' nebo 'ln_address'
    ln_address    TEXT,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    reward_czk  REAL    NOT NULL,                      -- odměna v CZK (např. 5.00)
    active      INTEGER NOT NULL DEFAULT 1,
    sort_order  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS task_completions (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id          INTEGER NOT NULL REFERENCES children(id),
    task_id           INTEGER NOT NULL REFERENCES tasks(id),
    week_key          TEXT    NOT NULL,                -- ISO týden, např. '2026-W22'
    status            TEXT    NOT NULL DEFAULT 'submitted',
    -- submitted | approved | rejected | settled
    reward_czk        REAL,                           -- snapshot CZK odměny při schválení
    rate_czk_per_btc  REAL,                           -- snapshot kurzu BTC/CZK při schválení
    reward_sats       INTEGER,                        -- přepočtená hodnota v sats
    submitted_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    reviewed_at       TEXT,
    review_note       TEXT,
    settled_at        TEXT
);

CREATE TABLE IF NOT EXISTS weekly_settlements (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id    INTEGER NOT NULL REFERENCES children(id),
    week_key    TEXT    NOT NULL,
    total_sats  INTEGER NOT NULL,
    total_czk   REAL    NOT NULL DEFAULT 0,            -- informativní součet v CZK
    status      TEXT    NOT NULL DEFAULT 'open',
    -- open | paid | failed
    payout_ref  TEXT,
    voucher_url TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    paid_at     TEXT,
    UNIQUE (child_id, week_key)
);

CREATE TABLE IF NOT EXISTS parent_auth (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    pin_hash        TEXT    NOT NULL,
    failed_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    TEXT,
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS btc_rate_cache (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    rate_czk    REAL    NOT NULL,                      -- 1 BTC v CZK
    fetched_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    action     TEXT NOT NULL,
    target_id  INTEGER,
    detail     TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
