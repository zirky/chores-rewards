from fastapi import APIRouter, Depends, HTTPException
from aiosqlite import Connection

from app.database import get_db
from app.models import TaskCreate, TaskUpdate, TaskOut
from app.auth import require_parent

router = APIRouter()


@router.get("/", response_model=list[TaskOut], summary="Seznam aktivních úkolů (dítě)")
async def list_tasks(db: Connection = Depends(get_db)):
    async with db.execute(
        "SELECT id, title, reward_sats, active, sort_order FROM tasks WHERE active=1 ORDER BY sort_order, id"
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.get("/all", response_model=list[TaskOut], summary="Všechny úkoly včetně neaktivních (rodič)")
async def list_all_tasks(
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    async with db.execute(
        "SELECT id, title, reward_sats, active, sort_order FROM tasks ORDER BY sort_order, id"
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.post("/", response_model=TaskOut, summary="Přidat nový úkol (rodič)")
async def create_task(
    body: TaskCreate,
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    cur = await db.execute(
        "INSERT INTO tasks (title, reward_sats, sort_order) VALUES (?, ?, ?) RETURNING id, title, reward_sats, active, sort_order",
        (body.title, body.reward_sats, body.sort_order),
    )
    row = await cur.fetchone()
    await db.execute("INSERT INTO audit_log (action, target_id, detail) VALUES ('task_created', ?, ?)",
                     (row["id"], body.title))
    await db.commit()
    return dict(row)


@router.patch("/{task_id}", response_model=TaskOut, summary="Upravit úkol (rodič)")
async def update_task(
    task_id: int,
    body: TaskUpdate,
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT * FROM tasks WHERE id=?", (task_id,)) as cur:
        existing = await cur.fetchone()
    if not existing:
        raise HTTPException(status_code=404, detail="Úkol nenalezen.")

    title       = body.title       if body.title       is not None else existing["title"]
    reward_sats = body.reward_sats  if body.reward_sats  is not None else existing["reward_sats"]
    active      = int(body.active) if body.active      is not None else existing["active"]
    sort_order  = body.sort_order   if body.sort_order   is not None else existing["sort_order"]

    await db.execute(
        "UPDATE tasks SET title=?, reward_sats=?, active=?, sort_order=? WHERE id=?",
        (title, reward_sats, active, sort_order, task_id),
    )
    await db.execute("INSERT INTO audit_log (action, target_id, detail) VALUES ('task_updated', ?, ?)",
                     (task_id, f"{title} / {reward_sats} sats"))
    await db.commit()

    async with db.execute("SELECT id, title, reward_sats, active, sort_order FROM tasks WHERE id=?", (task_id,)) as cur:
        row = await cur.fetchone()
    return dict(row)
