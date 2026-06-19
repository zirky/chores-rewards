from fastapi import APIRouter, Depends, HTTPException
from app.database import get_db
from app.routers.streak import (
    ensure_default_config, get_approved_days_in_month,
    compute_streaks_in_month, get_milestones_achieved,
    get_multiplier_factor
)
from datetime import date

router = APIRouter()


@router.post("/streak/{child_id}", summary="Simulace: vlož celý měsíc streak dat a vypočítej bonusy")
async def simulate_streak(child_id: int, db=Depends(get_db)):
    # Ověř že dítě existuje
    async with db.execute("SELECT id FROM children WHERE id = ?", (child_id,)) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, f"Dítě id={child_id} neexistuje.")

    # Zajisti výchozí streak konfiguraci
    await ensure_default_config(child_id, db)

    # Zjisti první existující aktivní úkol
    async with db.execute("SELECT id FROM tasks WHERE active = 1 ORDER BY id LIMIT 1") as cur:
        task_row = await cur.fetchone()
    if not task_row:
        raise HTTPException(400, "Nejsou žádné aktivní úkoly.")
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

    # Run A: 1.-3.6.
    for day in range(1, 4):
        await ins(f"2026-06-{day:02d}", 10)
    # Run B: 5.-7.6., 2x/den
    for day in range(5, 8):
        for h in range(2):
            await ins(f"2026-06-{day:02d}", 10 + h)
    # Run C: 9.-30.6.
    for day in range(9, 16):
        await ins(f"2026-06-{day:02d}", 10)
    for day in range(16, 23):
        for h in range(2):
            await ins(f"2026-06-{day:02d}", 10 + h)
    for day in range(23, 31):
        for h in range(4):
            await ins(f"2026-06-{day:02d}", 10 + h)

    await db.commit()

    # --- DEBUG: zjisti co vidí compute_streaks_in_month ---
    today = date.today()
    approved_days = await get_approved_days_in_month(child_id, 2026, 6, db)
    runs = compute_streaks_in_month(approved_days, 2026, 6, up_to_day=today)

    bonuses_written = []
    for run in runs:
        if not run["closed"]:
            continue
        milestones = await get_milestones_achieved(child_id, run["days"], db)
        factor = await get_multiplier_factor(child_id, run["max_per_day"], db)
        for m in milestones:
            sats = round(m["base_sats"] * factor)
            await db.execute(
                """
                INSERT INTO streak_bonuses
                    (child_id, streak_days, avg_per_day, sats, status, month_key, run_start, run_end)
                VALUES (?, ?, ?, ?, 'pending', '2026-06', ?, ?)
                """,
                (child_id, m["days"], run["max_per_day"], sats,
                 run["start"].isoformat(), run["end"].isoformat())
            )
            bonuses_written.append({
                "run_start": run["start"].isoformat(),
                "run_days": run["days"],
                "milestone_days": m["days"],
                "factor": factor,
                "sats": sats
            })
    await db.commit()

    return {
        "ok": True,
        "task_id_used": task_id,
        "approved_days_count": len(approved_days),
        "runs": [
            {
                "start": r["start"].isoformat(),
                "end": r["end"].isoformat(),
                "days": r["days"],
                "closed": r["closed"],
                "max_per_day": r["max_per_day"]
            } for r in runs
        ],
        "bonuses_written": bonuses_written
    }
