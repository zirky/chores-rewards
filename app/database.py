import aiosqlite
import os

DB_PATH     = os.getenv("DB_PATH",     "/app/data/chores.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "..", "sql", "init.sql")

# Migrace pro DB vytvořené před aktuální verzí.
# Každý příkaz je bezpečně ignorován pokud sloupec / tabulka již existuje.
MIGRATIONS = [
    # v0.2 – pro starší DB bez payout_id na task_completions
    "ALTER TABLE task_completions ADD COLUMN payout_id INTEGER REFERENCES payouts(id)",
    # v0.2 – pro starší DB bez tabulky payouts
    """
    CREATE TABLE IF NOT EXISTS payouts (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        child_id         INTEGER NOT NULL REFERENCES children(id),
        total_sats       INTEGER NOT NULL,
        total_czk        REAL    NOT NULL DEFAULT 0,
        status           TEXT    NOT NULL DEFAULT 'open',
        payout_method    TEXT    NOT NULL DEFAULT 'ln_address',
        ln_address       TEXT,
        ln_payment_hash  TEXT,
        created_at       TEXT    NOT NULL DEFAULT (datetime('now')),
        paid_at          TEXT
    )
    """,
    # v0.3 – week_key byl původně NOT NULL; nyní volitelný (settlement bez fixního týdne)
    # SQLite nepodporuje DROP NOT NULL, takže použijeme alternativu:
    # přidáme nový sloupec week_key2 nullable a přesuneme data
    # -- jednodušší: novou DB vytvoří init.sql správně; pro existující DB
    # musíme tabulku přejmenovat a znovu vytvořit
    """
    CREATE TABLE IF NOT EXISTS task_completions_new (
        id               INTEGER PRIMARY KEY AUTOINCREMENT,
        child_id         INTEGER NOT NULL REFERENCES children(id),
        task_id          INTEGER NOT NULL REFERENCES tasks(id),
        status           TEXT    NOT NULL DEFAULT 'submitted',
        week_key         TEXT,
        reward_czk       REAL,
        reward_sats      INTEGER,
        rate_czk_per_btc REAL,
        submitted_at     TEXT    NOT NULL DEFAULT (datetime('now')),
        reviewed_at      TEXT,
        review_note      TEXT,
        settled_at       TEXT,
        payout_id        INTEGER REFERENCES payouts(id)
    )
    """,
    """
    INSERT OR IGNORE INTO task_completions_new
        (id, child_id, task_id, status, week_key, reward_czk, reward_sats,
         rate_czk_per_btc, submitted_at, reviewed_at, review_note, settled_at, payout_id)
    SELECT id, child_id, task_id, status, week_key, reward_czk, reward_sats,
           rate_czk_per_btc, submitted_at, reviewed_at, review_note, settled_at, payout_id
    FROM task_completions
    """,
    "DROP TABLE IF EXISTS task_completions_old",
    "ALTER TABLE task_completions RENAME TO task_completions_old",
    "ALTER TABLE task_completions_new RENAME TO task_completions",
    "DROP TABLE IF EXISTS task_completions_old",
]


async def get_db() -> aiosqlite.Connection:
    """Dependency – vrátí připojení k databázi."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON")
        yield db


async def init_db():
    """Spustí init.sql a případné migrace při startu aplikace."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")

        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = f.read()
        await db.executescript(schema)

        for sql in MIGRATIONS:
            try:
                await db.execute(sql.strip())
                await db.commit()
            except Exception:
                pass  # sloupec / tabulka již existuje – v pořádku

        await db.commit()
