from fastapi import APIRouter, Depends, HTTPException
from aiosqlite import Connection
from datetime import datetime, timezone

from app.database import get_db
from app.models import CompletionCreate, CompletionReview, CompletionOut
from app.auth import require_parent

router = APIRouter()


def current_week_key() -> str:
    """Vrátí aktuální ISO týden ve formátu 2026-W22."""
    now = datetime.now(timezone.utc)
    year, week, _ = now.isocalendar()
    return f"{year}-W{week:02d}"


@router.post("/", summary="Dítě nahlásí splnění úkolu")
async def submit_completion(
    body: CompletionCreate,
    db: Connection = Depends(get_db),
):
    # Ověř, že dítě a úkol existují a úkol je aktivní
    async with db.execute("SELECT id FROM children WHERE id=? AND active=1", (body.child_id,)) as cur:
        if not await cur.fetchone():
            raise HTTPException(status_code=404, detail="Dítě nenalezeno.")
    async with db.execute("SELECT id, title, reward_sats FROM tasks WHERE id=? AND active=1", (body.task_id,)) as cur:
        task = await cur.fetchone()
    if not task:
        raise HTTPException(status_code=404, detail="Úkol nenalezen nebo není aktivní.")

    week_key = current_week_key()
    cur = await db.execute(
        "INSERT INTO task_completions (child_id, task_id, week_key) VALUES (?, ?, ?) RETURNING id, submitted_at",
        (body.child_id, body.task_id, week_key),
    )
    row = await cur.fetchone()
    await db.commit()
    return {
        "id": row["id"],
        "task_title": task["title"],
        "reward_sats": task["reward_sats"],
        "week_key": week_key,
        "status": "submitted",
        "submitted_at": row["submitted_at"],
    }


@router.get("/pending", summary="Seznam čekajících úkolů ke schválení (rodič)")
async def list_pending(
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    async with db.execute(
        """
        SELECT tc.id, tc.child_id, tc.task_id, t.title as task_title, t.reward_sats,
               tc.week_key, tc.status, tc.submitted_at, tc.reviewed_at, tc.review_note
        FROM task_completions tc
        JOIN tasks t ON t.id = tc.task_id
        WHERE tc.status = 'submitted'
        ORDER BY tc.submitted_at DESC
        """
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.patch("/{completion_id}/approve", summary="Schválit splnění (rodič)")
async def approve(
    completion_id: int,
    body: CompletionReview = CompletionReview(),
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT * FROM task_completions WHERE id=? AND status='submitted'", (completion_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Splnění nenalezeno nebo již zpracováno.")

    await db.execute(
        "UPDATE task_completions SET status='approved', reviewed_at=datetime('now'), review_note=? WHERE id=?",
        (body.note, completion_id),
    )
    await db.execute("INSERT INTO audit_log (action, target_id, detail) VALUES ('approved', ?, ?)",
                     (completion_id, body.note or ""))
    await db.commit()
    return {"status": "approved", "id": completion_id}


@router.patch("/{completion_id}/reject", summary="Zamítnout splnění (rodič)")
async def reject(
    completion_id: int,
    body: CompletionReview = CompletionReview(),
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    async with db.execute("SELECT * FROM task_completions WHERE id=? AND status='submitted'", (completion_id,)) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Splnění nenalezeno nebo již zpracováno.")

    await db.execute(
        "UPDATE task_completions SET status='rejected', reviewed_at=datetime('now'), review_note=? WHERE id=?",
        (body.note, completion_id),
    )
    await db.execute("INSERT INTO audit_log (action, target_id, detail) VALUES ('rejected', ?, ?)",
                     (completion_id, body.note or ""))
    await db.commit()
    return {"status": "rejected", "id": completion_id}
