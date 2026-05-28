import aiosqlite
import os

DB_PATH = os.getenv("DB_PATH", "/app/data/chores.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "..", "sql", "init.sql")

# Migrace: příkazy přidané po v0.1 – bezpečně ignorovány pokud již existují
MIGRATIONS = [
    # v0.2 – payout_id na task_completions, nová tabulka payouts
    "ALTER TABLE task_completions ADD COLUMN payout_id INTEGER REFERENCES payouts(id)",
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

        # Základní schéma (CREATE TABLE IF NOT EXISTS – bezpečné opakování)
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = f.read()
        await db.executescript(schema)

        # Migrace – každý příkaz spouštíme zvlášť a chybu "duplicate column" ignorujeme
        for sql in MIGRATIONS:
            try:
                await db.execute(sql.strip())
            except Exception:
                pass  # sloupec/tabulka již existuje – v pořádku

        await db.commit()
