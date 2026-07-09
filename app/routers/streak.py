import os
from fastapi import APIRouter, Depends, HTTPException
from app.auth import require_parent
from pydantic import BaseModel
from typing import List
from app.database import get_db
from datetime import date, timedelta

router = APIRouter()

# ---------------------------------------------------------------------------
# Konfigurace lookbacku pro streak
# ---------------------------------------------------------------------------

STREAK_LOOKBACK_DAYS = int(os.getenv("STREAK_LOOKBACK_DAYS", "0"))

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

class RankLabel(BaseModel):
    min_days: int
    label: str
    icon: str

class RankLabelsConfig(BaseModel):
    ranks: List[RankLabel]

# ---------------------------------------------------------------------------
# Vychozi rank definice (fallback pokud nejsou v DB)
# ---------------------------------------------------------------------------

DEFAULT_RANK_LEVELS = [
    {"min_days": 90, "icon": "🌋",     "label": "Nesmrtelný"},
    {"min_days": 60, "icon": "⚡",     "label": "Legenda"},
    {"min_days": 30, "icon": "☄️",     "label": "Chuck Norris"},
    {"min_days": 14, "icon": "🥋",     "label": "Cimrman"},
    {"min_days":  7, "icon": "🔥🔥🔥", "label": "Zapálený"},
    {"min_days":  3, "icon": "🔥🔥",   "label": "Pilný"},
    {"min_days":  1, "icon": "🔥",     "label": "Začátečník"},
]


async def _get_rank_levels(child_id: int, db) -> list:
    """Nacte rank levels z DB; pokud neexistuji, vrati defaulty."""
    async with db.execute(
        "SELECT min_days, label, icon FROM streak_rank_labels WHERE child_id = ? ORDER BY min_days DESC",
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    if rows:
        return [dict(r) for r in rows]
    return DEFAULT_RANK_LEVELS


async def _ensure_default_rank_labels(child_id: int, db):
    """Vlozi vychozi rank labels pokud pro dite jeste nejsou."""
    async with db.execute(
        "SELECT COUNT(*) FROM streak_rank_labels WHERE child_id = ?", (child_id,)
    ) as cur:
        count = (await cur.fetchone())[0]
    if count == 0:
        for level in DEFAULT_RANK_LEVELS:
            await db.execute(
                "INSERT INTO streak_rank_labels (child_id, min_days, label, icon) VALUES (?, ?, ?, ?)",
                (child_id, level["min_days"], level["label"], level["icon"])
            )
        await db.commit()


def _get_rank_from_levels(streak: int, rank_levels: list):
    for level in rank_levels:  # serazeno DESC podle min_days
        if streak >= level["min_days"]:
            return {"icon": level["icon"], "label": level["label"]}
    return {"icon": "💤", "label": "Žádný streak"}


# ---------------------------------------------------------------------------
# Pomocne funkce
# ---------------------------------------------------------------------------

async def ensure_default_config(child_id: int, db):
    """Vytvori vychozi konfiguraci pokud neexistuje."""
    async with db.execute(
        "SELECT COUNT(*) FROM streak_milestones WHERE child_id = ?", (child_id,)
    ) as cur:
        count = (await cur.fetchone())[0]

    if count == 0:
        defaults_milestones = [
            (3,  100),
            (7,  300),
            (14, 750),
            (30, 2000),
            (60, 5000),
            (90, 12000),
        ]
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

    await _ensure_default_rank_labels(child_id, db)
    await db.commit()


async def get_streak_since_date(child_id: int, db) -> date:
    """
    Vrátí datum, od kterého se má počítat streak:
    - pokud je STREAK_LOOKBACK_DAYS > 0, použije se today - N dní
    - jinak se použije první den s approved/settled aktivitou
    - fallback je dnešek
    """
    today = date.today()

    if STREAK_LOOKBACK_DAYS > 0:
        return today - timedelta(days=STREAK_LOOKBACK_DAYS)

    async with db.execute(
        """
        SELECT MIN(date(submitted_at)) AS first_day
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
        """,
        (child_id,)
    ) as cur:
        row = await cur.fetchone()

    if row and row["first_day"]:
        return date.fromisoformat(row["first_day"])

    return today


async def get_approved_days_in_window(child_id: int, since: date, db) -> dict:
    """Vrati dict {day_iso: count} pro approved/settled tasky od `since` do dnes."""
    async with db.execute(
        """
        SELECT date(submitted_at) AS day, COUNT(*) AS cnt
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
          AND date(submitted_at) >= ?
        GROUP BY day
        ORDER BY day
        """,
        (child_id, since.isoformat())
    ) as cur:
        rows = await cur.fetchall()
    return {r["day"]: r["cnt"] for r in rows}


async def get_pending_days_in_window(child_id: int, since: date, db) -> dict:
    async with db.execute(
        """
        SELECT date(submitted_at) AS day, COUNT(*) AS cnt
        FROM task_completions
        WHERE child_id = ?
          AND status = 'submitted'
          AND date(submitted_at) >= ?
        GROUP BY day
        ORDER BY day
        """,
        (child_id, since.isoformat())
    ) as cur:
        rows = await cur.fetchall()
    return {r["day"]: r["cnt"] for r in rows}


def compute_streaks_in_window(approved_days: dict, since: date, up_to: date) -> list:
    """
    Projde dny od `since` do `up_to` a vrati seznam runu.
    Kazdy run: {start, end, days, last_day_count, closed}
    Run je 'closed' pokud za nim prisel den bez aktivity (nebo up_to < today).
    """
    runs = []
    current_run = None
    today = date.today()

    d = since
    while d <= up_to:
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
        current_run["closed"] = (up_to < today)
        runs.append(current_run)

    return runs


async def get_best_milestone_for_run(child_id: int, streak_days: int, db) -> dict | None:
    """
    Vrátí POUZE nejvyšší dosažený milestone pro daný počet dní streaku.
    Milestony se NEKUMULUJÍ — za jeden run se vyplatí vždy jen jeden (nejvyšší) bonus.
    """
    async with db.execute(
        "SELECT days, base_sats FROM streak_milestones WHERE child_id = ? AND days <= ? ORDER BY days DESC LIMIT 1",
        (child_id, streak_days)
    ) as cur:
        row = await cur.fetchone()
    return dict(row) if row else None


async def get_milestones_achieved(child_id: int, streak_days: int, db) -> list:
    """
    Zachováno pro zpětnou kompatibilitu (použito ve streak widgetu).
    Interně vrátí jen jeden nejvyšší milestone (bez kumulace).
    """
    best = await get_best_milestone_for_run(child_id, streak_days, db)
    return [best] if best else []


async def get_multiplier_factor(child_id: int, tasks_per_day: int, db) -> float:
    """
    Vrátí multiplikační faktor podle počtu úkolů splněných za daný den.
    Parametr tasks_per_day = kolik úkolů bylo schváleno v daný den.
    """
    async with db.execute(
        "SELECT min_avg, factor FROM streak_multipliers WHERE child_id = ? ORDER BY min_avg DESC",
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    factor = 1.0
    for row in rows:
        if tasks_per_day >= int(row["min_avg"]):
            factor = row["factor"]
            break
    return factor


async def _write_streak_bonuses_for_closed_runs(child_id: int, db):
    """
    Projde vsechny uzavrene runy (run_end < today) a zapise chybejici bonusy.
    Za každý run se zapíše POUZE JEDEN bonus — nejvyšší dosažený milestone.
    Milestone bonus je pevna castka base_sats BEZ multiplikatoru.
    Duplicity brani UNIQUE(child_id, run_start, streak_days) v DB.
    Tato funkce se vola po kazdem schvaleni tasku.
    """
    today = date.today()
    since = await get_streak_since_date(child_id, db)

    approved_days = await get_approved_days_in_window(child_id, since, db)
    if not approved_days:
        return

    yesterday = today - timedelta(days=1)
    runs = compute_streaks_in_window(approved_days, since, yesterday)

    for run in runs:
        if not run.get("closed", False):
            continue

        best = await get_best_milestone_for_run(child_id, run["days"], db)
        if not best:
            continue

        try:
            await db.execute(
                """
                INSERT INTO streak_bonuses
                    (child_id, streak_days, tasks_per_day, sats, status, run_start, run_end)
                VALUES (?, ?, ?, ?, 'pending', ?, ?)
                """,
                (
                    child_id, best["days"], float(run["last_day_count"]), best["base_sats"],
                    run["start"].isoformat(), run["end"].isoformat()
                )
            )
        except Exception:
            # UNIQUE constraint violation = bonus jiz existuje, skip
            pass

    await db.commit()


async def compute_streak(child_id: int, db):
    today = date.today()
    since = await get_streak_since_date(child_id, db)

    approved_days = await get_approved_days_in_window(child_id, since, db)
    pending_days = await get_pending_days_in_window(child_id, since, db)

    runs = compute_streaks_in_window(approved_days, since, today)

    current_run = runs[-1] if runs else None
    current_streak = 0
    last_day_count = 0

    if current_run and not current_run["closed"]:
        current_streak = current_run["days"]
        last_day_count = current_run["last_day_count"]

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
        "total_runs": len([r for r in runs if r.get("closed")]),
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
    async with db.execute(
        "SELECT days, base_sats FROM streak_milestones WHERE child_id = ? AND days <= ? ORDER BY days DESC LIMIT 1",
        (child_id, streak)
    ) as cur:
        row = await cur.fetchone()
    if row:
        return {"days": row["days"], "base_sats": row["base_sats"]}
    return None


async def calculate_bonus(child_id: int, last_day_count: int, base_sats: int, db):
    """Preview pro widget – ukazuje potencialni milestone bonus (bez multiplikatoru)."""
    return base_sats


async def get_level_counts(child_id: int, db) -> list:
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

    rank_levels = await _get_rank_levels(child_id, db)
    counts = {level["label"]: 0 for level in rank_levels}
    for row in rows:
        rank = _get_rank_from_levels(row["max_days"], rank_levels)
        label = rank["label"]
        if label in counts:
            counts[label] += 1

    result = []
    for level in reversed(rank_levels):  # Zacatecnik -> Nesmrtelny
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
    """Vrati aktualni streak ditete. ?demo=1 vrati testovaci data."""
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
            "total_runs": 1,
        }
    else:
        streak_info = await compute_streak(child_id, db)

    # aktualizace bonusů pro uzavřené runy
    await _write_streak_bonuses_for_closed_runs(child_id, db)

    streak = streak_info["current_streak"]
    rank_levels = await _get_rank_levels(child_id, db)
    rank = _get_rank_from_levels(streak, rank_levels)
    next_milestone = await get_next_milestone(child_id, streak, db)
    current_milestone = await get_current_milestone(child_id, streak, db)

    bonus_preview = next_milestone["base_sats"] if next_milestone else None
    current_bonus_sats = current_milestone["base_sats"] if current_milestone else None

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


@router.get("/config/{child_id}", dependencies=[Depends(require_parent)])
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


@router.put("/config/{child_id}", dependencies=[Depends(require_parent)])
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


@router.get("/ranks/{child_id}", dependencies=[Depends(require_parent)])
async def get_rank_labels(child_id: int, db=Depends(get_db)):
    """Vrati editovatelne rank labely pro dite (rodic)."""
    await ensure_default_config(child_id, db)
    ranks = await _get_rank_levels(child_id, db)
    return {"ranks": ranks}


@router.put("/ranks/{child_id}", dependencies=[Depends(require_parent)])
async def save_rank_labels(child_id: int, cfg: RankLabelsConfig, db=Depends(get_db)):
    """Ulozi editovane rank labely (rodic). min_days musi odpovidat existujicim milestonum."""
    await db.execute("DELETE FROM streak_rank_labels WHERE child_id = ?", (child_id,))
    for r in cfg.ranks:
        await db.execute(
            "INSERT INTO streak_rank_labels (child_id, min_days, label, icon) VALUES (?, ?, ?, ?)",
            (child_id, r.min_days, r.label, r.icon)
        )
    await db.commit()
    return {"ok": True}


@router.get("/bonuses/{child_id}")
async def list_bonuses(child_id: int, db=Depends(get_db)):
    async with db.execute(
        """
        SELECT id, streak_days, tasks_per_day, sats, status, run_start, run_end, created_at
        FROM streak_bonuses
        WHERE child_id = ?
        ORDER BY created_at DESC
        """
        ,
        (child_id,)
    ) as cur:
        return [dict(r) for r in await cur.fetchall()]


@router.post("/bonuses/{child_id}/approve/{bonus_id}",
             dependencies=[Depends(require_parent)])
async def approve_bonus(child_id: int, bonus_id: int, db=Depends(get_db)):
    await db.execute(
        "UPDATE streak_bonuses SET status = 'approved' WHERE id = ? AND child_id = ?",
        (bonus_id, child_id)
    )
    await db.commit()
    return {"ok": True}
