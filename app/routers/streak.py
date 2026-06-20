from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import List, Optional
from app.database import get_db
from datetime import date, timedelta
import calendar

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
# Rank definice — jednoznačné ikony (1 emoji každý)
# ---------------------------------------------------------------------------

RANK_LEVELS = [
    {"min_days": 30, "icon": "☄️",  "label": "Chuck Norris"},
    {"min_days": 14, "icon": "🥋",  "label": "Cimrman"},
    {"min_days":  7, "icon": "🔥🔥🔥", "label": "Zapálený"},
    {"min_days":  3, "icon": "🔥🔥", "label": "Pilný"},
    {"min_days":  1, "icon": "🔥",   "label": "Začátečník"},
]

def get_rank(streak: int):
    for level in RANK_LEVELS:
        if streak >= level["min_days"]:
            return {"icon": level["icon"], "label": level["label"]}
    return {"icon": "💤", "label": "Žádný streak"}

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
        defaults_mult = [(1, 1.0), (2, 1.3), (3, 1.6), (4, 2.0)]
        for min_avg, factor in defaults_mult:
            await db.execute(
                "INSERT INTO streak_multipliers (child_id, min_avg, factor) VALUES (?, ?, ?)",
                (child_id, float(min_avg), factor)
            )
    await db.commit()


def _month_key(d: date) -> str:
    return d.strftime("%Y-%m")


def _last_day_of_month(d: date) -> date:
    last = calendar.monthrange(d.year, d.month)[1]
    return date(d.year, d.month, last)


async def get_approved_days_in_month(child_id: int, year: int, month: int, db) -> dict:
    month_start = date(year, month, 1).isoformat()
    month_end = _last_day_of_month(date(year, month, 1)).isoformat()
    async with db.execute(
        """
        SELECT date(submitted_at) AS day, COUNT(*) AS cnt
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
          AND date(submitted_at) >= ?
          AND date(submitted_at) <= ?
        GROUP BY day
        ORDER BY day
        """,
        (child_id, month_start, month_end)
    ) as cur:
        rows = await cur.fetchall()
    return {r["day"]: r["cnt"] for r in rows}


async def get_pending_days_in_month(child_id: int, year: int, month: int, db) -> dict:
    month_start = date(year, month, 1).isoformat()
    month_end = _last_day_of_month(date(year, month, 1)).isoformat()
    async with db.execute(
        """
        SELECT date(submitted_at) AS day, COUNT(*) AS cnt
        FROM task_completions
        WHERE child_id = ?
          AND status = 'submitted'
          AND date(submitted_at) >= ?
          AND date(submitted_at) <= ?
        GROUP BY day
        ORDER BY day
        """,
        (child_id, month_start, month_end)
    ) as cur:
        rows = await cur.fetchall()
    return {r["day"]: r["cnt"] for r in rows}


def compute_streaks_in_month(approved_days: dict, year: int, month: int, up_to_day: date = None) -> list:
    last_day = _last_day_of_month(date(year, month, 1))
    if up_to_day and up_to_day < last_day:
        last_day = up_to_day

    runs = []
    current_run = None

    d = date(year, month, 1)
    while d <= last_day:
        day_str = d.isoformat()
        has_task = day_str in approved_days

        if has_task:
            cnt = approved_days[day_str]
            if current_run is None:
                current_run = {
                    "start": d, "end": d, "days": 1,
                    "last_day_count": cnt,
                }
            else:
                current_run["end"] = d
                current_run["days"] += 1
                current_run["last_day_count"] = cnt
        else:
            if current_run is not None:
                current_run["closed"] = True
                runs.append(current_run)
                current_run = None

        d += timedelta(days=1)

    if current_run is not None:
        is_month_end = (last_day == _last_day_of_month(date(year, month, 1)))
        current_run["closed"] = is_month_end
        runs.append(current_run)

    return runs


async def get_milestones_achieved(child_id: int, streak_days: int, db) -> list:
    async with db.execute(
        "SELECT days, base_sats FROM streak_milestones WHERE child_id = ? AND days <= ? ORDER BY days",
        (child_id, streak_days)
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def get_multiplier_factor(child_id: int, last_day_count: int, db) -> float:
    async with db.execute(
        "SELECT min_avg, factor FROM streak_multipliers WHERE child_id = ? ORDER BY min_avg DESC",
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    factor = 1.0
    for row in rows:
        if last_day_count >= int(row["min_avg"]):
            factor = row["factor"]
            break
    return factor


async def close_month_bonuses(child_id: int, year: int, month: int, db):
    month_key = f"{year:04d}-{month:02d}"

    async with db.execute(
        "SELECT COUNT(*) FROM streak_bonuses WHERE child_id = ? AND month_key = ?",
        (child_id, month_key)
    ) as cur:
        count = (await cur.fetchone())[0]
    if count > 0:
        return

    approved_days = await get_approved_days_in_month(child_id, year, month, db)
    if not approved_days:
        return

    runs = compute_streaks_in_month(approved_days, year, month)
    bonuses_written = 0

    for run in runs:
        if not run["closed"]:
            continue
        milestones = await get_milestones_achieved(child_id, run["days"], db)
        factor = await get_multiplier_factor(child_id, run["last_day_count"], db)
        for m in milestones:
            sats = round(m["base_sats"] * factor)
            await db.execute(
                """
                INSERT INTO streak_bonuses
                    (child_id, streak_days, avg_per_day, sats, status, month_key, run_start, run_end)
                VALUES (?, ?, ?, ?, 'pending', ?, ?, ?)
                """,
                (child_id, m["days"], float(run["last_day_count"]), sats,
                 month_key, run["start"].isoformat(), run["end"].isoformat())
            )
            bonuses_written += 1

    if bonuses_written > 0:
        await db.commit()


async def maybe_close_previous_month(child_id: int, approval_date: date, db):
    today = date.today()
    prev_month_date = date(today.year, today.month, 1) - timedelta(days=1)
    prev_year = prev_month_date.year
    prev_month = prev_month_date.month

    month_key = f"{prev_year:04d}-{prev_month:02d}"
    async with db.execute(
        "SELECT COUNT(*) FROM streak_bonuses WHERE child_id = ? AND month_key = ?",
        (child_id, month_key)
    ) as cur:
        count = (await cur.fetchone())[0]

    if count == 0:
        async with db.execute(
            """
            SELECT COUNT(*) FROM task_completions
            WHERE child_id = ? AND status IN ('approved','settled')
              AND strftime('%Y-%m', submitted_at) = ?
            """,
            (child_id, month_key)
        ) as cur:
            activity = (await cur.fetchone())[0]
        if activity > 0:
            await close_month_bonuses(child_id, prev_year, prev_month, db)


async def compute_streak(child_id: int, db):
    today = date.today()
    approved_days = await get_approved_days_in_month(
        child_id, today.year, today.month, db
    )
    pending_days = await get_pending_days_in_month(
        child_id, today.year, today.month, db
    )

    runs = compute_streaks_in_month(approved_days, today.year, today.month, up_to_day=today)

    current_run = runs[-1] if runs else None
    current_streak = 0
    last_day_count = 0

    if current_run and not current_run["closed"]:
        current_streak = current_run["days"]
        last_day_count = current_run["last_day_count"]
    elif current_run and current_run["closed"]:
        current_streak = 0
        last_day_count = 0

    total_today = approved_days.get(today.isoformat(), 0)

    days_data = []
    for i in range(6, -1, -1):
        day = today - timedelta(days=i)
        day_str = day.isoformat()
        days_data.append({
            "date": day_str,
            "count": approved_days.get(day_str, 0),
            "pending": pending_days.get(day_str, 0),
        })

    return {
        "current_streak": current_streak,
        "last_day_count": last_day_count,
        "total_today": total_today,
        "days_data": days_data,
        "month_runs": len(runs),
    }


async def get_next_milestone(child_id: int, streak: int, db):
    async with db.execute(
        "SELECT days, base_sats FROM streak_milestones WHERE child_id = ? AND days > ? ORDER BY days ASC LIMIT 1",
        (child_id, streak)
    ) as cur:
        row = await cur.fetchone()
    if row:
        return {"days": row["days"], "base_sats": row["base_sats"]}
    return None


async def get_current_milestone(child_id: int, streak: int, db):
    """Vrátí nejvyšší dosažený milník pro aktuální streak."""
    async with db.execute(
        "SELECT days, base_sats FROM streak_milestones WHERE child_id = ? AND days <= ? ORDER BY days DESC LIMIT 1",
        (child_id, streak)
    ) as cur:
        row = await cur.fetchone()
    if row:
        return {"days": row["days"], "base_sats": row["base_sats"]}
    return None


async def calculate_bonus(child_id: int, last_day_count: int, base_sats: int, db):
    factor = await get_multiplier_factor(child_id, last_day_count, db)
    return round(base_sats * factor)


async def get_level_counts(child_id: int, db) -> list:
    """
    Vrátí počet uzavřených runů pro každý rank level z history streak_bonuses.
    Každý uzavřený run je reprezentován nejvyšším milníkem (max streak_days) v daném runu.
    """
    # Načteme všechny uzavřené runy (unikátní run_start+run_end kombinace s max streak_days)
    async with db.execute(
        """
        SELECT run_start, run_end, MAX(streak_days) as max_days
        FROM streak_bonuses
        WHERE child_id = ?
        GROUP BY run_start, run_end
        ORDER BY run_start
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()

    # Spočítáme kolik runů dosáhlo každého ranku
    counts = {level["label"]: 0 for level in RANK_LEVELS}
    for row in rows:
        rank = get_rank(row["max_days"])
        label = rank["label"]
        if label in counts:
            counts[label] += 1

    # Vrátíme jako array ve správném pořadí (od nejnižší po nejvyšší)
    result = []
    for level in reversed(RANK_LEVELS):  # Začátečník → Chuck Norris
        result.append({
            "label": level["label"],
            "icon": level["icon"],
            "count": counts.get(level["label"], 0),
        })
    return result


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/status/{child_id}")
async def streak_status(child_id: int, demo: bool = False, db=Depends(get_db)):
    """Vrátí aktuální streak dítěte. ?demo=1 vrátí testovací data."""
    await ensure_default_config(child_id, db)

    if demo:
        streak_info = {
            "current_streak": 5,
            "last_day_count": 2,
            "total_today": 2,
            "days_data": [
                {
                    "date": (date.today() - timedelta(days=i)).isoformat(),
                    "count": 2 if i < 5 else 0,
                    "pending": 1 if i == 0 else 0,
                }
                for i in range(6, -1, -1)
            ],
            "month_runs": 1,
        }
    else:
        streak_info = await compute_streak(child_id, db)

    streak = streak_info["current_streak"]
    rank = get_rank(streak)
    next_milestone = await get_next_milestone(child_id, streak, db)
    current_milestone = await get_current_milestone(child_id, streak, db)

    bonus_preview = None
    if next_milestone:
        bonus_preview = await calculate_bonus(
            child_id, streak_info["last_day_count"],
            next_milestone["base_sats"], db
        )

    current_bonus_sats = None
    if current_milestone:
        current_bonus_sats = await calculate_bonus(
            child_id, streak_info["last_day_count"],
            current_milestone["base_sats"], db
        )

    level_counts = await get_level_counts(child_id, db)

    return {
        **streak_info,
        "rank": rank,
        "next_milestone": next_milestone,
        "bonus_preview": bonus_preview,
        "current_milestone": current_milestone,
        "current_bonus_sats": current_bonus_sats,
        "level_counts": level_counts,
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
            (child_id, float(m.min_avg), m.factor)
        )
    await db.commit()
    return {"ok": True}


@router.get("/bonuses/{child_id}")
async def list_bonuses(child_id: int, db=Depends(get_db)):
    async with db.execute(
        """
        SELECT id, streak_days, avg_per_day, sats, status, month_key, run_start, run_end, created_at
        FROM streak_bonuses
        WHERE child_id = ?
        ORDER BY created_at DESC
        """,
        (child_id,)
    ) as cur:
        return [dict(r) for r in await cur.fetchall()]


@router.post("/bonuses/{child_id}/approve/{bonus_id}",
             dependencies=[Depends(__import__('app.auth', fromlist=['require_parent']).require_parent)])
async def approve_bonus(child_id: int, bonus_id: int, db=Depends(get_db)):
    await db.execute(
        "UPDATE streak_bonuses SET status = 'approved' WHERE id = ? AND child_id = ?",
        (bonus_id, child_id)
    )
    await db.commit()
    return {"ok": True}
