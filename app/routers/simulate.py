from fastapi import APIRouter, Depends, HTTPException
from app.database import get_db
from app.routers.completions import _write_streak_bonuses_for_closed_runs

router = APIRouter()


@router.post("/streak/{child_id}", summary="Simulace: vlož celý měsíc streak dat a vypočítej bonusy")
async def simulate_streak(child_id: int, db=Depends(get_db)):
    # Ověř že dítě existuje
    async with db.execute("SELECT id FROM children WHERE id = ?", (child_id,)) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, f"Dítě id={child_id} neexistuje. Nejdřív spusť /api/stats/seed nebo použij správné child_id.")

    # Zjisti první existující aktivní úkol
    async with db.execute("SELECT id FROM tasks WHERE active = 1 ORDER BY id LIMIT 1") as cur:
        task_row = await cur.fetchone()
    if not task_row:
        raise HTTPException(400, "Nejsou žádné aktivní úkoly. Nejdřív spusť /api/stats/seed.")
    task_id = task_row["id"]

    # Smaž starou simulaci pro červen
    await db.execute(
        """
        DELETE FROM task_completions
        WHERE child_id = ?
          AND strftime('%Y-%m', submitted_at) = '2026-06'
          AND reward_sats IS NULL
        """,
        (child_id,)
    )
    await db.execute(
        "DELETE FROM streak_bonuses WHERE child_id = ? AND month_key = '2026-06'",
        (child_id,)
    )
    await db.commit()

    # Helper pro vložení záznamu
    async def ins(day_str, hour):
        await db.execute(
            """
            INSERT INTO task_completions
                (child_id, task_id, status, reward_czk, submitted_at, reviewed_at)
            VALUES (?, ?, 'approved', 5.0, ?, ?)
            """,
            (child_id, task_id,
             f"{day_str} {hour:02d}:00:00",
             f"{day_str} 20:00:00")
        )

    # Run A: 1.-3.6., 1 ukol/den  (max=1, faktor 1.0)
    for day in range(1, 4):
        await ins(f"2026-06-{day:02d}", 10)

    # den 4 vynechán

    # Run B: 5.-7.6., 2 ukoly/den  (max=2, faktor 1.3)
    for day in range(5, 8):
        for h in range(2):
            await ins(f"2026-06-{day:02d}", 10 + h)

    # den 8 vynechán

    # Run C: 9.-30.6.
    # 9-15: 1 ukol/den
    for day in range(9, 16):
        await ins(f"2026-06-{day:02d}", 10)
    # 16-22: 2 ukoly/den
    for day in range(16, 23):
        for h in range(2):
            await ins(f"2026-06-{day:02d}", 10 + h)
    # 23-30: 4 ukoly/den  (max=4, faktor 2.0)
    for day in range(23, 31):
        for h in range(4):
            await ins(f"2026-06-{day:02d}", 10 + h)

    await db.commit()

    # Vypočítej bonusy za uzavřené runy
    await _write_streak_bonuses_for_closed_runs(child_id, db)

    # Vrať přehled
    async with db.execute(
        """
        SELECT streak_days, avg_per_day AS max_per_day, sats, status, run_start, run_end
        FROM streak_bonuses
        WHERE child_id = ? AND month_key = '2026-06'
        ORDER BY run_start, streak_days
        """,
        (child_id,)
    ) as cur:
        bonuses = [dict(r) for r in await cur.fetchall()]

    return {
        "ok": True,
        "task_id_used": task_id,
        "inserted_days": "1-3 (1x), 5-7 (2x), 9-15 (1x), 16-22 (2x), 23-30 (4x)",
        "bonuses_written": bonuses
    }
