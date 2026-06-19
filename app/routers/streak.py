from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List
from app.database import get_db
from datetime import date, timedelta

router = APIRouter()

# ---------------------------------------------------------------------------
# Pydantic modely
# ---------------------------------------------------------------------------

class Milestone(BaseModel):
    days: int
    base_sats: int

class Multiplier(BaseModel):
    min_avg: float
    factor: float

class StreakConfig(BaseModel):
    milestones: List[Milestone]
    multipliers: List[Multiplier]

# ---------------------------------------------------------------------------
# Pomocné funkce
# ---------------------------------------------------------------------------

async def ensure_default_config(child_id: int, db):
    """Vytvoří výchozí konfiguraci pokud neexistuje."""
    async with db.execute(
        "SELECT COUNT(*) FROM streak_milestones WHERE child_id = ?", (child_id,)
    ) as cur:
        count = (await cur.fetchone())[0]

    if count == 0:
        defaults_milestones = [(3, 100), (7, 300), (14, 750), (30, 2000)]
        for days, sats in defaults_milestones:
            await db.execute(
                "INSERT INTO streak_milestones (child_id, days, base_sats) VALUES (?, ?, ?)",
                (child_id, days, sats)
            )

    async with db.execute(
        "SELECT COUNT(*) FROM streak_multipliers WHERE child_id = ?", (child_id,)
    ) as cur:
        count = (await cur.fetchone())[0]

    if count == 0:
        defaults_mult = [(1.0, 1.0), (1.5, 1.3), (2.0, 1.6), (2.5, 2.0)]
        for min_avg, factor in defaults_mult:
            await db.execute(
                "INSERT INTO streak_multipliers (child_id, min_avg, factor) VALUES (?, ?, ?)",
                (child_id, min_avg, factor)
            )
    await db.commit()


async def compute_streak(child_id: int, db):
    """
    Vrátí:
      current_streak  – počet dní v řadě (schválené/settled úkoly)
      days_data       – posledních 7 dní [{date, count}]
      total_today     – počet schválených úkolů dnes
      avg_per_day     – průměr úkolů/den v aktuálním streaku
    Reset nastane když den nemá žádný schválený úkol (zamítnuté = jako kdyby nebyly).
    """
    async with db.execute(
        """
        SELECT date(submitted_at) AS day, COUNT(*) AS cnt
        FROM task_completions
        WHERE child_id = ? AND status IN ('approved','settled')
        GROUP BY day
        ORDER BY day DESC
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()

    approved_days = {r["day"]: r["cnt"] for r in rows}

    # Spočítej streak od dneška zpětně
    today = date.today()
    streak = 0
    total_tasks = 0
    d = today
    while True:
        day_str = d.isoformat()
        if day_str in approved_days:
            streak += 1
            total_tasks += approved_days[day_str]
            d -= timedelta(days=1)
        else:
            break

    avg_per_day = round(total_tasks / streak, 2) if streak > 0 else 0.0

    # Posledních 7 dní pro mini-graf
    days_data = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        day_str = day.isoformat()
        days_data.append({
            "date": day_str,
            "count": approved_days.get(day_str, 0)
        })

    return {
        "current_streak": streak,
        "avg_per_day": avg_per_day,
        "total_today": approved_days.get(today.isoformat(), 0),
        "days_data": days_data
    }


def get_rank(streak: int):
    if streak >= 30:
        return {"icon": "🥇", "label": "Zlatá medaile"}
    elif streak >= 14:
        return {"icon": "🥈", "label": "Stříbrná medaile"}
    elif streak >= 7:
        return {"icon": "🔥🔥🔥", "label": "Šampion"}
    elif streak >= 3:
        return {"icon": "🔥🔥", "label": "Pilný"}
    elif streak >= 1:
        return {"icon": "🔥", "label": "Začátečník"}
    else:
        return {"icon": "💤", "label": "Žádný streak"}


async def get_next_milestone(child_id: int, streak: int, db):
    async with db.execute(
        "SELECT days, base_sats FROM streak_milestones WHERE child_id = ? AND days > ? ORDER BY days ASC LIMIT 1",
        (child_id, streak)
    ) as cur:
        row = await cur.fetchone()
    if row:
        return {"days": row["days"], "base_sats": row["base_sats"]}
    return None


async def calculate_bonus(child_id: int, streak: int, avg_per_day: float, base_sats: int, db):
    async with db.execute(
        "SELECT min_avg, factor FROM streak_multipliers WHERE child_id = ? ORDER BY min_avg DESC",
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    factor = 1.0
    for row in rows:
        if avg_per_day >= row["min_avg"]:
            factor = row["factor"]
            break
    return round(base_sats * factor)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/status/{child_id}")
async def streak_status(child_id: int, demo: bool = False, db=Depends(get_db)):
    """Vrátí aktuální streak dítěte. ?demo=1 vrátí testovací data."""
    await ensure_default_config(child_id, db)

    if demo:
        streak_info = {
            "current_streak": 14,
            "avg_per_day": 2.1,
            "total_today": 2,
            "days_data": [
                {"date": (date.today() - timedelta(days=i)).isoformat(), "count": 2 if i < 14 else 0}
                for i in range(6, -1, -1)
            ]
        }
    else:
        streak_info = await compute_streak(child_id, db)

    streak = streak_info["current_streak"]
    rank = get_rank(streak)
    next_milestone = await get_next_milestone(child_id, streak, db)

    bonus_preview = None
    if next_milestone:
        bonus_preview = await calculate_bonus(
            child_id, streak, streak_info["avg_per_day"],
            next_milestone["base_sats"], db
        )

    return {
        **streak_info,
        "rank": rank,
        "next_milestone": next_milestone,
        "bonus_preview": bonus_preview
    }


@router.get("/config/{child_id}")
async def get_config(child_id: int, db=Depends(get_db)):
    await ensure_default_config(child_id, db)
    async with db.execute(
        "SELECT id, days, base_sats FROM streak_milestones WHERE child_id = ? ORDER BY days",
        (child_id,)
    ) as cur:
        milestones = [dict(r) for r in await cur.fetchall()]
    async with db.execute(
        "SELECT id, min_avg, factor FROM streak_multipliers WHERE child_id = ? ORDER BY min_avg",
        (child_id,)
    ) as cur:
        multipliers = [dict(r) for r in await cur.fetchall()]
    return {"milestones": milestones, "multipliers": multipliers}


@router.put("/config/{child_id}")
async def save_config(child_id: int, cfg: StreakConfig, db=Depends(get_db)):
    await db.execute("DELETE FROM streak_milestones WHERE child_id = ?", (child_id,))
    await db.execute("DELETE FROM streak_multipliers WHERE child_id = ?", (child_id,))
    for m in cfg.milestones:
        await db.execute(
            "INSERT INTO streak_milestones (child_id, days, base_sats) VALUES (?, ?, ?)",
            (child_id, m.days, m.base_sats)
        )
    for m in cfg.multipliers:
        await db.execute(
            "INSERT INTO streak_multipliers (child_id, min_avg, factor) VALUES (?, ?, ?)",
            (child_id, m.min_avg, m.factor)
        )
    await db.commit()
    return {"ok": True}


@router.get("/bonuses/{child_id}")
async def list_bonuses(child_id: int, db=Depends(get_db)):
    async with db.execute(
        """
        SELECT id, streak_days, avg_per_day, sats, status, created_at
        FROM streak_bonuses
        WHERE child_id = ?
        ORDER BY created_at DESC
        """,
        (child_id,)
    ) as cur:
        return [dict(r) for r in await cur.fetchall()]


@router.post("/bonuses/{child_id}/approve/{bonus_id}")
async def approve_bonus(child_id: int, bonus_id: int, db=Depends(get_db)):
    await db.execute(
        "UPDATE streak_bonuses SET status = 'approved' WHERE id = ? AND child_id = ?",
        (bonus_id, child_id)
    )
    await db.commit()
    return {"ok": True}
