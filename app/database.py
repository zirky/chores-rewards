import aiosqlite
import os

DB_PATH = os.getenv("DB_PATH", "/app/data/chores.db")
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "..", "sql", "init.sql")


async def get_db() -> aiosqlite.Connection:
    """Dependency – vrátí připojení k databázi."""
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("PRAGMA foreign_keys = ON")
        yield db


async def init_db():
    """Spustí init.sql při startu aplikace."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
            schema = f.read()
        await db.executescript(schema)
        await db.commit()
