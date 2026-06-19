from fastapi import APIRouter, Depends
from app.database import get_db
from app.routers.completions import _write_streak_bonuses_for_closed_runs

router = APIRouter()


@router.post("/streak/{child_id}", summary="Simulace: vlož celý měsíc streak dat a vypočítej bonusy")
async def simulate_streak(child_id: int, db=Depends(get_db)):
    """
    Smaže stará simulovaná data pro child_id a vlož modelový měsíc:

    Run A: 1.–3.6. – 1 úkol/den  (max=1, faktor 1.0)  → bonus 3 dní = 100 sats
    Run B: 5.–7.6. – 2 úkoly/den (max=2, faktor 1.3)  → bonus 3 dní = 130 sats
    Run C: 9.–30.6. s různým počtem úkolů:
           9.–15.6.  – 1 úkol/den
           16.–22.6. – 2 úkoly/den
           23.–30.6. – 4 úkoly/den  ← max=4, faktor 2.0
           → bonus 3 dní=200, 7 dní=600, 14 dní=1500 sats
    """
    # Smaž starou simulaci (pouze záznamy bez reward_sats = simulované)
    await db.execute(
        """
        DELETE FROM task_completions
        WHERE child_id = ?
          AND strftime('%Y-%m', submitted_at) = '2026-06'
          AND reward_sats IS NULL
        """,
        (child_id,)
    )
    # Smaž staré streak bonusy za červen
    await db.execute(
        "DELETE FROM streak_bonuses WHERE child_id = ? AND month_key = '2026-06'",
        (child_id,)
    )
    await db.commit()

    # --- Run A: 1.-3.6., 1 ukol/den ---
    for day in range(1, 4):
        d = f"2026-06-{day:02d}"
        await db.execute(
            "INSERT INTO task_completions (child_id, task_id, status, reward_czk, submitted_at, reviewed_at) VALUES (?, 1, 'approved', 5.0, ?, ?)",
            (child_id, f"{d} 10:00:00", f"{d} 20:00:00")
        )
    # den 4 vynechán

    # --- Run B: 5.-7.6., 2 ukoly/den ---
    for day in range(5, 8):
        d = f"2026-06-{day:02d}"
        for t_offset in range(2):
            await db.execute(
                "INSERT INTO task_completions (child_id, task_id, status, reward_czk, submitted_at, reviewed_at) VALUES (?, 1, 'approved', 5.0, ?, ?)",
                (child_id, f"{d} {10 + t_offset}:00:00", f"{d} 20:00:00")
            )
    # den 8 vynechán

    # --- Run C: 9.-30.6. s různým počtem ---
    # 9-15: 1 ukol/den
    for day in range(9, 16):
        d = f"2026-06-{day:02d}"
        await db.execute(
            "INSERT INTO task_completions (child_id, task_id, status, reward_czk, submitted_at, reviewed_at) VALUES (?, 1, 'approved', 5.0, ?, ?)",
            (child_id, f"{d} 10:00:00", f"{d} 20:00:00")
        )
    # 16-22: 2 ukoly/den
    for day in range(16, 23):
        d = f"2026-06-{day:02d}"
        for t_offset in range(2):
            await db.execute(
                "INSERT INTO task_completions (child_id, task_id, status, reward_czk, submitted_at, reviewed_at) VALUES (?, 1, 'approved', 5.0, ?, ?)",
                (child_id, f"{d} {10 + t_offset}:00:00", f"{d} 20:00:00")
            )
    # 23-30: 4 ukoly/den
    for day in range(23, 31):
        d = f"2026-06-{day:02d}"
        for t_offset in range(4):
            await db.execute(
                "INSERT INTO task_completions (child_id, task_id, status, reward_czk, submitted_at, reviewed_at) VALUES (?, 1, 'approved', 5.0, ?, ?)",
                (child_id, f"{d} {10 + t_offset}:00:00", f"{d} 20:00:00")
            )

    await db.commit()

    # Vypočítej bonusy za uzavřené runy (A a B jsou uzavřeny, C je otevřený – dnes je 19.6.)
    await _write_streak_bonuses_for_closed_runs(child_id, db)

    # Vrať přehled
    async with db.execute(
        """
        SELECT streak_days, avg_per_day AS max_per_day, sats, status, run_start, run_end
        FROM streak_bonuses WHERE child_id = ? AND month_key = '2026-06'
        ORDER BY run_start, streak_days
        """,
        (child_id,)
    ) as cur:
        bonuses = [dict(r) for r in await cur.fetchall()]

    return {
        "ok": True,
        "inserted_days": "1-3, 5-7, 9-30 June",
        "bonuses_written": bonuses
    }
