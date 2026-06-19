import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.database import init_db
from app.routers import auth, tasks, children, completions, settlements, stats, streak

DEV_MODE = os.getenv("ENV", "production").lower() in ("development", "dev", "test")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    if DEV_MODE:
        # Automatický seed při startu v dev módu (pokud nejsou žádná data)
        import aiosqlite
        from app.database import DB_PATH
        async with aiosqlite.connect(DB_PATH) as db:
            db.row_factory = aiosqlite.Row
            async with db.execute("SELECT COUNT(*) as cnt FROM children") as cur:
                row = await cur.fetchone()
                if row["cnt"] == 0:
                    # Prázdná DB v dev – spusť seed automaticky
                    import httpx
                    # seed se spustí přes interní volání po startu – viz níže
                    pass  # ruční POST /api/stats/seed stačí
    yield


app = FastAPI(
    title="Chores & Rewards API",
    description="API pro správu úkolů a odměn dětí",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router,        prefix="/api/auth",        tags=["auth"])
app.include_router(tasks.router,       prefix="/api/tasks",       tags=["tasks"])
app.include_router(children.router,    prefix="/api/children",    tags=["children"])
app.include_router(completions.router, prefix="/api/completions", tags=["completions"])
app.include_router(settlements.router, prefix="/api/settlements", tags=["settlements"])
app.include_router(stats.router,       prefix="/api/stats",       tags=["stats"])
app.include_router(streak.router,      prefix="/api/streak",      tags=["streak"])
