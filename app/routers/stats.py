import os
from fastapi import APIRouter, Depends, HTTPException
from app.database import get_db

router = APIRouter()

DEV_MODE = os.getenv("ENV", "production").lower() in ("development", "dev", "test")


async def _delete_seed_data(db):
    """Smaže seed data ve správném pořadí (respektuje FK)."""
    # Smaž completions navázané na seed úkoly NEBO seed děti NEBO označené review_note
    await db.execute(
        """
        DELETE FROM task_completions
        WHERE review_note = 'seed'
           OR task_id IN (SELECT id FROM tasks WHERE title LIKE '[SEED]%')
           OR child_id IN (SELECT id FROM children WHERE name LIKE '[SEED]%')
        """
    )
    # Payouts navázané na seed děti
    try:
        await db.execute(
            "DELETE FROM payouts WHERE child_id IN (SELECT id FROM children WHERE name LIKE '[SEED]%')"
        )
    except Exception:
        pass
    # Nyní již nic neblokuje smazaní tasks a children
    await db.execute("DELETE FROM tasks WHERE title LIKE '[SEED]%'")
    await db.execute("DELETE FROM children WHERE name LIKE '[SEED]%'")
    await db.commit()


# ---------------------------------------------------------------------------
# Seed endpoint – jen v dev módu
# ---------------------------------------------------------------------------

@router.post("/seed", summary="Vloží testovací data (pouze DEV)")
async def seed_data(db=Depends(get_db)):
    if not DEV_MODE:
        raise HTTPException(403, "Seed je dostupný pouze v DEV módu (ENV=development)")

    await _delete_seed_data(db)

    # Děti
    cur = await db.execute(
        "INSERT INTO children (name, active, payout_method) VALUES (?, 1, 'voucher')",
        ("[SEED] Honza",)
    )
    child1 = cur.lastrowid
    cur = await db.execute(
        "INSERT INTO children (name, active, payout_method) VALUES (?, 1, 'voucher')",
        ("[SEED] Karolína",)
    )
    child2 = cur.lastrowid
    await db.commit()

    # Úkoly
    cur = await db.execute(
        "INSERT INTO tasks (title, reward_czk, active, sort_order) VALUES (?, ?, 1, 1)",
        ("[SEED] Umýt nádobí", 10.0)
    )
    task1 = cur.lastrowid
    cur = await db.execute(
        "INSERT INTO tasks (title, reward_czk, active, sort_order) VALUES (?, ?, 1, 2)",
        ("[SEED] Uklidit pokoj", 15.0)
    )
    task2 = cur.lastrowid
    cur = await db.execute(
        "INSERT INTO tasks (title, reward_czk, active, sort_order) VALUES (?, ?, 1, 3)",
        ("[SEED] Venčit psa", 20.0)
    )
    task3 = cur.lastrowid
    await db.commit()

    import random
    from datetime import datetime, timedelta

    random.seed(42)
    entries = []
    base = datetime.now()
    tasks = [task1, task2, task3]
    rewards = {task1: 10.0, task2: 15.0, task3: 20.0}

    # ── Posledních 6 měsíců (starší data) ────────────────────────────────
    for child_id in [child1, child2]:
        for days_ago in range(180, 8, -1):
            day = base - timedelta(days=days_ago)
            if days_ago % 5 == 0:
                count = random.randint(3, 4)
            elif random.random() < 0.65:
                count = random.randint(1, 2)
            else:
                continue

            for seq in range(count):
                task_id = random.choice(tasks)
                reward = rewards[task_id]
                status = random.choice(["approved", "settled", "approved", "settled"])
                hour = 8 + seq * 2 + random.randint(0, 1)
                minute = random.randint(0, 59)
                ts = day.replace(hour=min(hour, 22), minute=minute, second=0)
                entries.append((
                    child_id, task_id, status,
                    day.strftime("%Y-%W"),
                    reward,
                    int(reward * 1000),
                    1500000.0,
                    ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "seed"
                ))

    # ── Posledních 7 dní – husté, 2-4 úkoly/den, vždy approved ──────────
    multi_days = {0, 3, 5}  # tyto dny mají 4 úkoly (test multiplikátoru)

    for child_id in [child1, child2]:
        for days_ago in range(7, -1, -1):
            day = base - timedelta(days=days_ago)
            count = 4 if days_ago in multi_days else random.randint(2, 3)

            for seq in range(count):
                task_id = tasks[seq % len(tasks)]
                reward = rewards[task_id]
                status = "approved"
                hour = 7 + seq * 2
                minute = random.randint(5, 55)
                ts = day.replace(hour=min(hour, 22), minute=minute, second=0)
                entries.append((
                    child_id, task_id, status,
                    day.strftime("%Y-%W"),
                    reward,
                    int(reward * 1000),
                    1500000.0,
                    ts.strftime("%Y-%m-%d %H:%M:%S"),
                    "seed"
                ))

    await db.executemany(
        """
        INSERT INTO task_completions
            (child_id, task_id, status, week_key, reward_czk, reward_sats,
             rate_czk_per_btc, submitted_at, review_note)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        entries
    )
    await db.commit()

    return {
        "ok": True,
        "inserted": len(entries),
        "children": [child1, child2],
        "tasks": [task1, task2, task3],
        "note": "Posledních 7 dní: 2-4 úkoly/den (dny 0,3,5 = 4 úkoly pro test multiplikátoru). Starší data: approved/settled pouze."
    }


@router.delete("/seed", summary="Odstraní testovací data (pouze DEV)")
async def delete_seed(db=Depends(get_db)):
    if not DEV_MODE:
        raise HTTPException(403, "Seed je dostupný pouze v DEV módu")
    await _delete_seed_data(db)
    return {"ok": True, "message": "Seed data odstraněna"}


# ---------------------------------------------------------------------------
# Earnings endpoint
# ---------------------------------------------------------------------------

@router.get("/earnings/{child_id}", summary="Graf výdělků dítěte")
async def earnings(child_id: int, period: str = "current_month", db=Depends(get_db)):
    """
    period:
      'week'          - posledních 7 dní (po dnech)
      'month'         - posledních 30 dní (po dnech)
      'current_month' - posledních 12 měsíců (po měsících)  ← výchozí
      'all'           - všechna data (po měsících)
    """
    if period not in ("week", "month", "current_month", "all"):
        raise HTTPException(400, "period musí být 'week', 'month', 'current_month' nebo 'all'")

    async with db.execute("SELECT id, name FROM children WHERE id = ?", (child_id,)) as cur:
        child = await cur.fetchone()
    if not child:
        raise HTTPException(404, f"Dítě s id={child_id} neexistuje")

    if period in ("current_month", "all"):
        where_date = "" if period == "all" else "AND submitted_at >= date('now', '-12 months')"
        async with db.execute(
            f"""
            SELECT strftime('%Y-%m', submitted_at) AS label,
                   ROUND(SUM(reward_czk), 2)       AS total_czk,
                   SUM(reward_sats)                AS total_sats,
                   COUNT(*)                        AS count
            FROM task_completions
            WHERE child_id = ?
              AND status IN ('approved', 'settled')
              {where_date}
            GROUP BY label
            ORDER BY label
            """,
            (child_id,),
        ) as cur:
            rows = await cur.fetchall()
    else:
        days = 7 if period == "week" else 30
        async with db.execute(
            """
            SELECT date(submitted_at)          AS label,
                   ROUND(SUM(reward_czk), 2)   AS total_czk,
                   SUM(reward_sats)             AS total_sats,
                   COUNT(*)                    AS count
            FROM task_completions
            WHERE child_id = ?
              AND status IN ('approved', 'settled')
              AND submitted_at >= date('now', ? || ' days')
            GROUP BY label
            ORDER BY label
            """,
            (child_id, f"-{days}"),
        ) as cur:
            rows = await cur.fetchall()

    return {
        "child_id": child_id,
        "child_name": child["name"],
        "period": period,
        "data": [dict(r) for r in rows]
    }


# ---------------------------------------------------------------------------
# Souhrn dítěte
# ---------------------------------------------------------------------------

@router.get("/summary/{child_id}", summary="Celkový souhrn výdělků dítěte")
async def summary(child_id: int, db=Depends(get_db)):
    async with db.execute("SELECT id, name FROM children WHERE id = ?", (child_id,)) as cur:
        child = await cur.fetchone()
    if not child:
        raise HTTPException(404, f"Dítě s id={child_id} neexistuje")

    async with db.execute(
        """
        SELECT
            COUNT(*)                        AS total_completions,
            ROUND(SUM(reward_czk), 2)       AS total_czk,
            SUM(reward_sats)                AS total_sats,
            ROUND(AVG(reward_czk), 2)       AS avg_czk_per_task,
            MIN(date(submitted_at))         AS first_completion,
            MAX(date(submitted_at))         AS last_completion
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
        """,
        (child_id,),
    ) as cur:
        row = await cur.fetchone()

    async with db.execute(
        """
        SELECT ROUND(SUM(reward_czk), 2) AS czk, SUM(reward_sats) AS sats, COUNT(*) AS count
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
          AND strftime('%Y-%m', submitted_at) = strftime('%Y-%m', 'now')
        """,
        (child_id,),
    ) as cur:
        this_month = await cur.fetchone()

    return {
        "child_id": child_id,
        "child_name": child["name"],
        "overall": dict(row) if row else {},
        "this_month": dict(this_month) if this_month else {}
    }


# ---------------------------------------------------------------------------
# Přehled všech dětí
# ---------------------------------------------------------------------------

@router.get("/overview", summary="Přehled výdělků všech dětí (posledních 30 dní)")
async def overview(db=Depends(get_db)):
    async with db.execute(
        """
        SELECT c.id, c.name,
               ROUND(SUM(tc.reward_czk), 2) AS total_czk,
               SUM(tc.reward_sats)          AS total_sats,
               COUNT(tc.id)                 AS completions
        FROM children c
        LEFT JOIN task_completions tc
               ON tc.child_id = c.id
              AND tc.status IN ('approved', 'settled')
              AND tc.submitted_at >= date('now', '-30 days')
        WHERE c.active = 1
        GROUP BY c.id
        ORDER BY total_czk DESC NULLS LAST
        """
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]
