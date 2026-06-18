from fastapi import APIRouter, Depends, HTTPException
from app.database import get_db

router = APIRouter()


@router.get("/earnings/{child_id}", summary="Graf výdělků dítěte po dnech")
async def earnings(child_id: int, period: str = "all", db=Depends(get_db)):
    """period: 'week' (7 dní), 'month' (30 dní), 'all' (všechna data)"""
    if period not in ("week", "month", "all"):
        raise HTTPException(400, "period musí být 'week', 'month' nebo 'all'")

    if period == "all":
        where_date = ""
        params = (child_id,)
    else:
        days = 7 if period == "week" else 30
        where_date = "AND submitted_at >= date('now', ? || ' days')"
        params = (child_id, f"-{days}")

    async with db.execute(
        f"""
        SELECT date(submitted_at) AS day,
               SUM(reward_czk)   AS total_czk,
               SUM(reward_sats)  AS total_sats,
               COUNT(*)          AS count
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
          {where_date}
        GROUP BY day
        ORDER BY day
        """,
        params,
    ) as cur:
        rows = await cur.fetchall()

    return [dict(r) for r in rows]
