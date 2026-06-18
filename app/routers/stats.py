from fastapi import APIRouter, Depends, HTTPException
from app.database import get_db
from app.auth import require_parent

router = APIRouter()


@router.get("/earnings/{child_id}", summary="Graf výdělků dítěte po dnech")
async def earnings(child_id: int, period: str = "week", db=Depends(get_db)):
    """period: 'week' (7 dní) nebo 'month' (30 dní). Veřejné – dítě i rodič."""
    if period not in ("week", "month"):
        raise HTTPException(400, "period musí být 'week' nebo 'month'")

    days = 7 if period == "week" else 30

    async with db.execute(
        """
        SELECT date(submitted_at) AS day,
               SUM(reward_czk)   AS total_czk,
               SUM(reward_sats)  AS total_sats,
               COUNT(*)          AS count
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
          AND submitted_at >= date('now', ? || ' days')
        GROUP BY day
        ORDER BY day
        """,
        (child_id, f"-{days}"),
    ) as cur:
        rows = await cur.fetchall()

    return [dict(r) for r in rows]
