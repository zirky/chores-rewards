from fastapi import APIRouter, Depends, HTTPException
from app.database import get_db

router = APIRouter()


@router.get("/earnings/{child_id}", summary="Graf výdělků dítěte")
async def earnings(child_id: int, period: str = "all", db=Depends(get_db)):
    """
    period:
      'week'          - posledních 7 dní (po dnech)
      'month'         - posledních 30 dní (po dnech)
      'current_month' - posledních 12 měsíců (po měsících)
      'all'           - všechna data (po dnech)
    """
    if period not in ("week", "month", "current_month", "all"):
        raise HTTPException(400, "period musí být 'week', 'month', 'current_month' nebo 'all'")

    if period == "current_month":
        # Posledních 12 měsíců seskupeno po měsících
        async with db.execute(
            """
            SELECT strftime('%Y-%m', submitted_at) AS month,
                   SUM(reward_czk)                 AS total_czk,
                   SUM(reward_sats)                AS total_sats,
                   COUNT(*)                        AS count
            FROM task_completions
            WHERE child_id = ?
              AND status IN ('approved', 'settled')
              AND submitted_at >= date('now', '-12 months')
            GROUP BY month
            ORDER BY month
            """,
            (child_id,),
        ) as cur:
            rows = await cur.fetchall()
        return [dict(r) for r in rows]

    # Po dnech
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
