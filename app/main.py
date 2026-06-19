from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from app.database import init_db
from app.routers import auth, tasks, children, completions, settlements, stats, streak


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="Chores & Rewards API", lifespan=lifespan)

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
