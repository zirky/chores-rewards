import os
from datetime import date, timedelta
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import require_parent
from app.database import get_db

router = APIRouter()

STREAK_LOOKBACK_DAYS = int(os.getenv("STREAK_LOOKBACK_DAYS", "0"))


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


DEFAULT_RANK_LEVELS = [
    {"min_days": 90, "icon": "🌋", "label": "Nesmrtelný"},
    {"min_days": 60, "icon": "⚡", "label": "Legenda"},
    {"min_days": 30, "icon": "☄️", "label": "Chuck Norris"},
    {"min_days": 14, "icon": "🥋", "label": "Cimrman"},
    {"min_days": 7, "icon": "🔥🔥🔥", "label": "Zapálený"},
    {"min_days": 3, "icon": "🔥🔥", "label": "Pilný"},
    {"min_days": 1, "icon": "🔥", "label": "Začátečník"},
]


async def _get_rank_levels(child_id: int, db) -> list:
    async with db.execute(
        """
        SELECT min_days, label, icon
        FROM streak_rank_labels
        WHERE child_id = ?
        ORDER BY min_days DESC
        """,
        (child_id,),
    ) as cur:
        rows = await cur.fetchall()

    if rows:
        return [dict(row) for row in rows]

    return DEFAULT_RANK_LEVELS


async def _ensure_default_rank_labels(child_id: int, db):
    async with db.execute(
        "SELECT COUNT(*) FROM streak_rank_labels WHERE child_id = ?",
        (child_id,),
    ) as cur:
        count = (await cur.fetchone())[0]

    if count == 0:
        for level in DEFAULT_RANK_LEVELS:
            await db.execute(
                """
                INSERT INTO streak_rank_labels
                    (child_id, min_days, label, icon)
                VALUES (?, ?, ?, ?)
                """,
                (
                    child_id,
                    level["min_days"],
                    level["label"],
                    level["icon"],
                ),
            )

        await db.commit()


def _get_rank_from_levels(streak: int, rank_levels: list):
    for level in rank_levels:
        if streak >= level["min_days"]:
            return {
                "icon": level["icon"],
                "label": level["label"],
            }

    return {
        "icon": "💤",
        "label": "Žádný streak",
    }


async def ensure_default_config(child_id: int, db):
    async with db.execute(
        "SELECT COUNT(*) FROM streak_milestones WHERE child_id = ?",
        (child_id,),
    ) as cur:
        count = (await cur.fetchone())[0]

    if count == 0:
        for days, sats in [
            (3, 100),
            (7, 300),
            (14, 750),
            (30, 2000),
            (60, 5000),
            (90, 12000),
        ]:
            await db.execute(
                """
                INSERT INTO streak_milestones (child_id, days, base_sats)
                VALUES (?, ?, ?)
                """,
                (child_id, days, sats),
            )

    async with db.execute(
        "SELECT COUNT(*) FROM streak_multipliers WHERE child_id = ?",
        (child_id,),
    ) as cur:
        count = (await cur.fetchone())[0]

    if count == 0:
        for min_avg, factor in [
            (1, 1.0),
            (2, 1.3),
            (3, 1.6),
            (4, 2.0),
        ]:
            await db.execute(
                """
                INSERT INTO streak_multipliers (child_id, min_avg, factor)
                VALUES (?, ?, ?)
                """,
                (child_id, float(min_avg), factor),
            )

    await _ensure_default_rank_labels(child_id, db)
    await db.commit()


async def get_streak_since_date(child_id: int, db) -> date:
    today = date.today()

    if STREAK_LOOKBACK_DAYS > 0:
        return today - timedelta(days=STREAK_LOOKBACK_DAYS)

    async with db.execute(
        """
        SELECT MIN(date(submitted_at, 'localtime')) AS first_day
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
        """,
        (child_id,),
    ) as cur:
        row = await cur.fetchone()

    if row and row["first_day"]:
        return date.fromisoformat(row["first_day"])

    return today


async def get_approved_days_in_window(child_id: int, since: date, db) -> dict:
    async with db.execute(
        """
        SELECT date(submitted_at, 'localtime') AS day, COUNT(*) AS cnt
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
          AND date(submitted_at, 'localtime') >= ?
        GROUP BY day
        ORDER BY day
        """,
        (child_id, since.isoformat()),
    ) as cur:
        rows = await cur.fetchall()

    return {
        row["day"]: row["cnt"]
        for row in rows
    }


async def get_pending_days_in_window(child_id: int, since: date, db) -> dict:
    async with db.execute(
        """
        SELECT date(submitted_at, 'localtime') AS day, COUNT(*) AS cnt
        FROM task_completions
        WHERE child_id = ?
          AND status = 'submitted'
          AND date(submitted_at, 'localtime') >= ?
        GROUP BY day
        ORDER BY day
        """,
        (child_id, since.isoformat()),
    ) as cur:
        rows = await cur.fetchall()

    return {
        row["day"]: row["cnt"]
        for row in rows
    }


def compute_streaks_in_window(
    approved_days: dict,
    since: date,
    up_to: date,
) -> list:
    """
    Vrátí seznam streaků mezi `since` a `up_to`.

    closed=False znamená, že řada končí v `up_to` a stále může pokračovat.
    closed=True znamená, že řadu přerušil den bez schváleného úkolu.
    """
    runs = []
    current_run = None
    current_day = since

    while current_day <= up_to:
        day_str = current_day.isoformat()
        has_task = day_str in approved_days

        if has_task:
            count = approved_days[day_str]

            if current_run is None:
                current_run = {
                    "start": current_day,
                    "end": current_day,
                    "days": 1,
                    "last_day_count": count,
                }
            else:
                current_run["end"] = current_day
                current_run["days"] += 1
                current_run["last_day_count"] = count

        elif current_run is not None:
            current_run["closed"] = True
            runs.append(current_run)
            current_run = None

        current_day += timedelta(days=1)

    if current_run is not None:
        current_run["closed"] = False
        runs.append(current_run)

    return runs


async def get_best_milestone_for_run(
    child_id: int,
    streak_days: int,
    db,
) -> dict | None:
    async with db.execute(
        """
        SELECT days, base_sats
        FROM streak_milestones
        WHERE child_id = ?
          AND days <= ?
        ORDER BY days DESC
        LIMIT 1
        """,
        (child_id, streak_days),
    ) as cur:
        row = await cur.fetchone()

    return dict(row) if row else None


async def get_milestones_achieved(
    child_id: int,
    streak_days: int,
    db,
) -> list:
    best = await get_best_milestone_for_run(child_id, streak_days, db)
    return [best] if best else []


async def get_multiplier_factor(
    child_id: int,
    tasks_per_day: int,
    db,
) -> float:
    async with db.execute(
        """
        SELECT min_avg, factor
        FROM streak_multipliers
        WHERE child_id = ?
        ORDER BY min_avg DESC
        """,
        (child_id,),
    ) as cur:
        rows = await cur.fetchall()

    factor = 1.0

    for row in rows:
        if tasks_per_day >= int(row["min_avg"]):
            factor = row["factor"]
            break

    return factor


async def _write_streak_bonus_for_reached_milestone(child_id: int, db):
    """
    Vytvoří samostatný pending streak bonus okamžitě po dosažení milníku.

    Tato funkce se volá až po schválení úkolu. Bonus vznikne pouze tehdy,
    pokud má aktuálně otevřená řada přesně tolik dní, kolik je nastavený
    milestone. Existující unikátní index:

        (child_id, run_start, streak_days)

    zajistí, že opakované volání ani retry nevytvoří duplicitní bonus.
    """
    today = date.today()
    since = await get_streak_since_date(child_id, db)
    approved_days = await get_approved_days_in_window(child_id, since, db)

    if today.isoformat() not in approved_days:
        return

    runs = compute_streaks_in_window(
        approved_days=approved_days,
        since=since,
        up_to=today,
    )
    current_run = runs[-1] if runs else None

    if not current_run or current_run.get("closed", False):
        return

    streak_days = current_run["days"]

    async with db.execute(
        """
        SELECT days, base_sats
        FROM streak_milestones
        WHERE child_id = ?
          AND days = ?
        """,
        (child_id, streak_days),
    ) as cur:
        milestone = await cur.fetchone()

    if not milestone:
        return

    await db.execute(
        """
        INSERT OR IGNORE INTO streak_bonuses
            (
                child_id,
                streak_days,
                tasks_per_day,
                sats,
                status,
                run_start,
                run_end
            )
        VALUES (?, ?, ?, ?, 'pending', ?, ?)
        """,
        (
            child_id,
            milestone["days"],
            float(current_run["last_day_count"]),
            milestone["base_sats"],
            current_run["start"].isoformat(),
            current_run["end"].isoformat(),
        ),
    )

    await db.commit()


async def compute_streak(child_id: int, db):
    today = date.today()
    yesterday = today - timedelta(days=1)
    since = await get_streak_since_date(child_id, db)

    approved_days = await get_approved_days_in_window(child_id, since, db)
    pending_days = await get_pending_days_in_window(child_id, since, db)

    current_streak = 0
    last_day_count = 0

    today_str = today.isoformat()
    yesterday_str = yesterday.isoformat()

    if today_str in approved_days:
        runs = compute_streaks_in_window(
            approved_days,
            since,
            today,
        )
        last_run = runs[-1] if runs else None

        if last_run and not last_run["closed"]:
            current_streak = last_run["days"]
            last_day_count = last_run["last_day_count"]

    elif yesterday_str in approved_days:
        runs = compute_streaks_in_window(
            approved_days,
            since,
            yesterday,
        )
        last_run = runs[-1] if runs else None

        if last_run and not last_run["closed"]:
            current_streak = last_run["days"]
            last_day_count = last_run["last_day_count"]

    total_today = approved_days.get(today_str, 0)

    days_data = []

    for index in range(6, -1, -1):
        current_day = today - timedelta(days=index)
        current_day_str = current_day.isoformat()

        days_data.append(
            {
                "date": current_day_str,
                "count": approved_days.get(current_day_str, 0),
                "pending": pending_days.get(current_day_str, 0),
            }
        )

    runs_all = compute_streaks_in_window(
        approved_days,
        since,
        today,
    )

    return {
        "current_streak": current_streak,
        "last_day_count": last_day_count,
        "total_today": total_today,
        "days_data": days_data,
        "total_runs": len(
            [run for run in runs_all if run.get("closed")]
        ),
    }


async def get_next_milestone(child_id: int, streak: int, db):
    async with db.execute(
        """
        SELECT days, base_sats
        FROM streak_milestones
        WHERE child_id = ?
          AND days > ?
        ORDER BY days ASC
        LIMIT 1
        """,
        (child_id, streak),
    ) as cur:
        row = await cur.fetchone()

    if not row:
        return None

    return {
        "days": row["days"],
        "base_sats": row["base_sats"],
    }


async def get_current_milestone(child_id: int, streak: int, db):
    async with db.execute(
        """
        SELECT days, base_sats
        FROM streak_milestones
        WHERE child_id = ?
          AND days <= ?
        ORDER BY days DESC
        LIMIT 1
        """,
        (child_id, streak),
    ) as cur:
        row = await cur.fetchone()

    if not row:
        return None

    return {
        "days": row["days"],
        "base_sats": row["base_sats"],
    }


async def calculate_bonus(
    child_id: int,
    last_day_count: int,
    base_sats: int,
    db,
):
    return base_sats


async def get_level_counts(child_id: int, db) -> list:
    async with db.execute(
        """
        SELECT run_start, run_end, MAX(streak_days) AS max_days
        FROM streak_bonuses
        WHERE child_id = ?
        GROUP BY run_start, run_end
        ORDER BY run_start
        """,
        (child_id,),
    ) as cur:
        rows = await cur.fetchall()

    rank_levels = await _get_rank_levels(child_id, db)
    counts = {
        level["label"]: 0
        for level in rank_levels
    }

    for row in rows:
        rank = _get_rank_from_levels(
            row["max_days"],
            rank_levels,
        )
        label = rank["label"]

        if label in counts:
            counts[label] += 1

    result = []

    for level in reversed(rank_levels):
        result.append(
            {
                "label": level["label"],
                "icon": level["icon"],
                "count": counts.get(level["label"], 0),
            }
        )

    return result


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/status/{child_id}")
async def streak_status(
    child_id: int,
    demo: bool = False,
    db=Depends(get_db),
):
    await ensure_default_config(child_id, db)

    if demo:
        streak_info = {
            "current_streak": 5,
            "last_day_count": 2,
            "total_today": 2,
            "days_data": [
                {
                    "date": (date.today() - timedelta(days=index)).isoformat(),
                    "count": 2 if index < 5 else 0,
                    "pending": 1 if index == 0 else 0,
                }
                for index in range(6, -1, -1)
            ],
            "total_runs": 1,
        }
    else:
        streak_info = await compute_streak(child_id, db)

    streak = streak_info["current_streak"]
    rank_levels = await _get_rank_levels(child_id, db)
    rank = _get_rank_from_levels(streak, rank_levels)

    next_milestone = await get_next_milestone(
        child_id,
        streak,
        db,
    )
    current_milestone = await get_current_milestone(
        child_id,
        streak,
        db,
    )
    level_counts = await get_level_counts(child_id, db)

    return {
        **streak_info,
        "rank": rank,
        "next_milestone": next_milestone,
        "bonus_preview": (
            next_milestone["base_sats"]
            if next_milestone
            else None
        ),
        "current_milestone": current_milestone,
        "current_bonus_sats": (
            current_milestone["base_sats"]
            if current_milestone
            else None
        ),
        "level_counts": level_counts,
    }


@router.get(
    "/config/{child_id}",
    dependencies=[Depends(require_parent)],
)
async def get_config(child_id: int, db=Depends(get_db)):
    await ensure_default_config(child_id, db)

    async with db.execute(
        """
        SELECT id, days, base_sats
        FROM streak_milestones
        WHERE child_id = ?
        ORDER BY days
        """,
        (child_id,),
    ) as cur:
        milestones = [
            dict(row)
            for row in await cur.fetchall()
        ]

    async with db.execute(
        """
        SELECT id, min_avg, factor
        FROM streak_multipliers
        WHERE child_id = ?
        ORDER BY min_avg
        """,
        (child_id,),
    ) as cur:
        multipliers = [
            dict(row)
            for row in await cur.fetchall()
        ]

    return {
        "milestones": milestones,
        "multipliers": multipliers,
    }


@router.put(
    "/config/{child_id}",
    dependencies=[Depends(require_parent)],
)
async def save_config(
    child_id: int,
    cfg: StreakConfig,
    db=Depends(get_db),
):
    await db.execute(
        "DELETE FROM streak_milestones WHERE child_id = ?",
        (child_id,),
    )
    await db.execute(
        "DELETE FROM streak_multipliers WHERE child_id = ?",
        (child_id,),
    )

    for milestone in cfg.milestones:
        await db.execute(
            """
            INSERT INTO streak_milestones (child_id, days, base_sats)
            VALUES (?, ?, ?)
            """,
            (
                child_id,
                milestone.days,
                milestone.base_sats,
            ),
        )

    for multiplier in cfg.multipliers:
        await db.execute(
            """
            INSERT INTO streak_multipliers (child_id, min_avg, factor)
            VALUES (?, ?, ?)
            """,
            (
                child_id,
                float(multiplier.min_avg),
                multiplier.factor,
            ),
        )

    await db.commit()

    return {"ok": True}


@router.get(
    "/ranks/{child_id}",
    dependencies=[Depends(require_parent)],
)
async def get_rank_labels(child_id: int, db=Depends(get_db)):
    await ensure_default_config(child_id, db)

    return {
        "ranks": await _get_rank_levels(child_id, db),
    }


@router.put(
    "/ranks/{child_id}",
    dependencies=[Depends(require_parent)],
)
async def save_rank_labels(
    child_id: int,
    cfg: RankLabelsConfig,
    db=Depends(get_db),
):
    await db.execute(
        "DELETE FROM streak_rank_labels WHERE child_id = ?",
        (child_id,),
    )

    for rank in cfg.ranks:
        await db.execute(
            """
            INSERT INTO streak_rank_labels
                (child_id, min_days, label, icon)
            VALUES (?, ?, ?, ?)
            """,
            (
                child_id,
                rank.min_days,
                rank.label,
                rank.icon,
            ),
        )

    await db.commit()

    return {"ok": True}


@router.get("/bonuses/{child_id}")
async def list_bonuses(child_id: int, db=Depends(get_db)):
    async with db.execute(
        """
        SELECT
            id,
            streak_days,
            tasks_per_day,
            sats,
            status,
            run_start,
            run_end,
            created_at
        FROM streak_bonuses
        WHERE child_id = ?
        ORDER BY created_at DESC
        """,
        (child_id,),
    ) as cur:
        return [
            dict(row)
            for row in await cur.fetchall()
        ]


@router.post(
    "/bonuses/{child_id}/approve/{bonus_id}",
    dependencies=[Depends(require_parent)],
)
async def approve_bonus(
    child_id: int,
    bonus_id: int,
    db=Depends(get_db),
):
    await db.execute(
        """
        UPDATE streak_bonuses
        SET status = 'approved'
        WHERE id = ?
          AND child_id = ?
        """,
        (bonus_id, child_id),
    )
    await db.commit()

    return {"ok": True}
