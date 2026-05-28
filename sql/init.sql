-- Inicializační schéma pro chores-rewards MVP
-- Spouští se automaticky při prvním startu aplikace

CREATE TABLE IF NOT EXISTS children (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    active        INTEGER NOT NULL DEFAULT 1,
    payout_method TEXT    NOT NULL DEFAULT 'ln_address',  -- 'ln_address' (primární) nebo 'voucher' (fallback)
    ln_address    TEXT,                                    -- např. alias@bitlifi.com
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS tasks (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    title       TEXT    NOT NULL,
    reward_czk  REAL    NOT NULL,                         -- odměna v CZK (např. 5.00)
    active      INTEGER NOT NULL DEFAULT 1,
    sort_order  INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS task_completions (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id          INTEGER NOT NULL REFERENCES children(id),
    task_id           INTEGER NOT NULL REFERENCES tasks(id),
    status            TEXT    NOT NULL DEFAULT 'submitted',
    -- submitted | approved | rejected | settled
    reward_czk        REAL,                               -- snapshot CZK odměny při schválení
    rate_czk_per_btc  REAL,                               -- snapshot kurzu BTC/CZK při schválení
    reward_sats       INTEGER,                            -- přepočtená hodnota v sats
    submitted_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    reviewed_at       TEXT,
    review_note       TEXT,
    settled_at        TEXT,
    payout_id         INTEGER REFERENCES payouts(id)      -- odkaz na výplatu (NULL = dosud nevyplaceno)
);

-- Výplata nevyplacených schválených odměn pro konkrétní dítě
-- Bez fixního týdenního okna – bere vše schválené od poslední výplaty
CREATE TABLE IF NOT EXISTS payouts (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    child_id         INTEGER NOT NULL REFERENCES children(id),
    total_sats       INTEGER NOT NULL,
    total_czk        REAL    NOT NULL DEFAULT 0,          -- informativní součet v CZK
    status           TEXT    NOT NULL DEFAULT 'open',
    -- open | paid | failed
    payout_method    TEXT    NOT NULL DEFAULT 'ln_address', -- 'ln_address' nebo 'voucher'
    ln_address       TEXT,                                -- Lightning adresa použitá při výplatě
    ln_payment_hash  TEXT,                                -- payment_hash (přímý payout) nebo voucher ID (fallback)
    created_at       TEXT    NOT NULL DEFAULT (datetime('now')),
    paid_at          TEXT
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
    rate_czk    REAL    NOT NULL,                         -- 1 BTC v CZK
    fetched_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS audit_log (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    action     TEXT NOT NULL,
    target_id  INTEGER,
    detail     TEXT,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
