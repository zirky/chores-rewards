from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException

from app.auth import (
    require_parent,
    get_optional_credentials,
    get_child_id_from_token,
    is_parent_token,
)
from app.coingecko import czk_to_sats, get_btc_czk_rate
from app.database import get_db
from app.models import CompletionCreate, CompletionReview, CompletionResponse
from app.routers.streak import _write_streak_bonus_for_reached_milestone

router = APIRouter()


def _week_bounds(d: date):
    """Vrátí pondělí a neděli ISO týdne obsahujícího dané datum."""
    monday = d - timedelta(days=d.weekday())
    sunday = monday + timedelta(days=6)

    return monday, sunday


def _completion_day(submitted_at: str) -> date:
    """
    Vrátí lokální kalendářní den, do kterého úkol patří.

    SQLite ukládá `submitted_at` typicky jako:
    YYYY-MM-DD HH:MM:SS.
    Pro ISO hodnoty s `T` a případným offsetem funguje také.
    """
    try:
        return datetime.fromisoformat(
            submitted_at.replace("Z", "+00:00")
        ).date()
    except ValueError:
        return date.fromisoformat(submitted_at[:10])


@router.post("", summary="Dítě nahlásí splnění úkolu")
async def submit_completion(
    body: CompletionCreate,
    token: Optional[str] = Depends(get_optional_credentials),
    db=Depends(get_db),
):
    async with db.execute(
        "SELECT id, pin_hash FROM children WHERE id = ? AND active = 1",
        (body.child_id,),
    ) as cur:
        child = await cur.fetchone()

    if not child:
        raise HTTPException(404, "Dítě nenalezeno")

    # Dítě s PINem: zápis povolen jen s tokenem tohoto dítěte (nebo rodiče)
    if child["pin_hash"]:
        allowed = bool(token) and (
            get_child_id_from_token(token) == body.child_id
            or is_parent_token(token)
        )
        if not allowed:
            raise HTTPException(
                401,
                "Přihlas se svým PINem.",
            )

    async with db.execute(
        """
        SELECT id, daily_limit, weekly_limit, shared
        FROM tasks
        WHERE id = ? AND active = 1
        """,
        (body.task_id,),
    ) as cur:
        task = await cur.fetchone()

    if not task:
        raise HTTPException(404, "Úkol nenalezen nebo není aktivní")

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Běžný úkol: limit je společný pro všechny děti (splní ho jen jedno dítě).
    # Sdílený úkol: každé dítě má svůj vlastní limit.
    global_limit = not bool(task["shared"])

    daily_limit = (
        task["daily_limit"]
        if task["daily_limit"] is not None
        else 1
    )

    if daily_limit > 0:
        if global_limit:
            async with db.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM task_completions
                WHERE task_id = ?
                  AND date(submitted_at) = ?
                  AND status != 'rejected'
                """,
                (body.task_id, today_str),
            ) as cur:
                row = await cur.fetchone()
        else:
            async with db.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM task_completions
                WHERE child_id = ?
                  AND task_id = ?
                  AND date(submitted_at) = ?
                  AND status != 'rejected'
                """,
                (
                    body.child_id,
                    body.task_id,
                    today_str,
                ),
            ) as cur:
                row = await cur.fetchone()

        if row["cnt"] >= daily_limit:
            limit_label = (
                f"{daily_limit}x"
                if daily_limit > 1
                else "jednou"
            )

            raise HTTPException(
                429,
                (
                    "Tento úkol lze dnes splnit nejvýše "
                    f"{limit_label}. Zkus to zítra!"
                ),
            )

    weekly_limit = (
        task["weekly_limit"]
        if task["weekly_limit"] is not None
        else 0
    )

    if weekly_limit > 0:
        today = datetime.now(timezone.utc).date()
        monday, sunday = _week_bounds(today)

        if global_limit:
            async with db.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM task_completions
                WHERE task_id = ?
                  AND date(submitted_at) >= ?
                  AND date(submitted_at) <= ?
                  AND status != 'rejected'
                """,
                (
                    body.task_id,
                    monday.isoformat(),
                    sunday.isoformat(),
                ),
            ) as cur:
                row = await cur.fetchone()
        else:
            async with db.execute(
                """
                SELECT COUNT(*) AS cnt
                FROM task_completions
                WHERE child_id = ?
                  AND task_id = ?
                  AND date(submitted_at) >= ?
                  AND date(submitted_at) <= ?
                  AND status != 'rejected'
                """,
                (
                    body.child_id,
                    body.task_id,
                    monday.isoformat(),
                    sunday.isoformat(),
                ),
            ) as cur:
                row = await cur.fetchone()

        if row["cnt"] >= weekly_limit:
            limit_label = (
                f"{weekly_limit}x"
                if weekly_limit > 1
                else "jednou"
            )

            raise HTTPException(
                429,
                (
                    "Tento úkol lze tento týden splnit nejvýše "
                    f"{limit_label}. Zkus to příští týden!"
                ),
            )

    async with db.execute(
        """
        INSERT INTO task_completions (child_id, task_id, status)
        VALUES (?, ?, 'submitted')
        """,
        (body.child_id, body.task_id),
    ) as cur:
        completion_id = cur.lastrowid

    await db.commit()

    return {
        "id": completion_id,
        "status": "submitted",
    }


@router.get(
    "/today",
    summary="Dnešní počty splnění podle úkolu a dítěte (pro dětský pohled)",
)
async def get_today_counts(db=Depends(get_db)):
    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    async with db.execute(
        """
        SELECT task_id, child_id, COUNT(*) AS cnt
        FROM task_completions
        WHERE date(submitted_at) = ?
          AND status != 'rejected'
        GROUP BY task_id, child_id
        """,
        (today_str,),
    ) as cur:
        rows = await cur.fetchall()

    return [dict(row) for row in rows]


@router.get(
    "/pending",
    summary="Rodič: seznam čekajících na schválení",
    dependencies=[Depends(require_parent)],
)
async def get_pending(db=Depends(get_db)):
    async with db.execute(
        """
        SELECT
            tc.id,
            tc.child_id,
            tc.task_id,
            t.title AS task_title,
            c.name AS child_name,
            t.reward_czk,
            tc.status,
            tc.submitted_at,
            tc.reviewed_at,
            tc.review_note
        FROM task_completions tc
        JOIN tasks t ON t.id = tc.task_id
        JOIN children c ON c.id = tc.child_id
        WHERE tc.status = 'submitted'
        ORDER BY tc.submitted_at
        """
    ) as cur:
        rows = await cur.fetchall()

    return [dict(row) for row in rows]


@router.get(
    "/history/{child_id}",
    summary="Historie splněných úkolů dítěte",
)
async def get_history(child_id: int, db=Depends(get_db)):
    async with db.execute(
        "SELECT id FROM children WHERE id = ?",
        (child_id,),
    ) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, "Dítě nenalezeno")

    async with db.execute(
        """
        SELECT
            tc.id,
            tc.child_id,
            tc.task_id,
            t.title AS task_title,
            tc.status,
            tc.reward_czk,
            tc.reward_sats,
            tc.base_reward_sats,
            tc.rate_czk_per_btc,
            tc.submitted_at,
            tc.reviewed_at,
            tc.review_note,
            tc.settled_at,
            tc.payout_id
        FROM task_completions tc
        JOIN tasks t ON t.id = tc.task_id
        WHERE tc.child_id = ?
        ORDER BY tc.submitted_at DESC
        """,
        (child_id,),
    ) as cur:
        rows = await cur.fetchall()

    return [dict(row) for row in rows]


@router.patch(
    "/{completion_id}/approve",
    summary="Rodič: schválí úkol",
    dependencies=[Depends(require_parent)],
)
async def approve_completion(
    completion_id: int,
    body: CompletionReview,
    db=Depends(get_db),
):
    async with db.execute(
        """
        SELECT
            tc.id,
            tc.status,
            tc.child_id,
            tc.submitted_at,
            t.reward_czk
        FROM task_completions tc
        JOIN tasks t ON t.id = tc.task_id
        WHERE tc.id = ?
        """,
        (completion_id,),
    ) as cur:
        row = await cur.fetchone()

    if not row:
        raise HTTPException(404, "Completion nenalezeno")

    if row["status"] != "submitted":
        raise HTTPException(
            400,
            f"Nelze schválit – aktuální stav: {row['status']}",
        )

    try:
        rate = await get_btc_czk_rate()
        base_reward_sats = czk_to_sats(
            row["reward_czk"],
            rate,
        )
    except Exception as exc:
        raise HTTPException(
            503,
            f"Nepodařilo se získat BTC kurz: {exc}",
        )

    now = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    await db.execute(
        """
        UPDATE task_completions
        SET
            status = 'approved',
            reviewed_at = ?,
            review_note = ?,
            reward_czk = ?,
            rate_czk_per_btc = ?,
            base_reward_sats = ?,
            reward_sats = ?
        WHERE id = ?
        """,
        (
            now,
            body.note,
            row["reward_czk"],
            rate,
            base_reward_sats,
            base_reward_sats,
            completion_id,
        ),
    )

    await db.execute(
        """
        INSERT INTO audit_log (action, target_id, detail)
        VALUES ('approved', ?, ?)
        """,
        (
            completion_id,
            f"rate={rate}, base_sats={base_reward_sats}",
        ),
    )

    await db.commit()

    completion_day = _completion_day(row["submitted_at"])

    await _write_streak_bonus_for_reached_milestone(
        row["child_id"],
        db,
        completion_day=completion_day,
    )

    return {
        "id": completion_id,
        "status": "approved",
        "reward_czk": row["reward_czk"],
        "rate_czk_per_btc": rate,
        "base_reward_sats": base_reward_sats,
        "reward_sats": base_reward_sats,
    }


@router.patch(
    "/{completion_id}/reject",
    summary="Rodič: zamítne úkol",
    dependencies=[Depends(require_parent)],
)
async def reject_completion(
    completion_id: int,
    body: CompletionReview,
    db=Depends(get_db),
):
    async with db.execute(
        """
        SELECT id, status
        FROM task_completions
        WHERE id = ?
        """,
        (completion_id,),
    ) as cur:
        row = await cur.fetchone()

    if not row:
        raise HTTPException(404, "Completion nenalezeno")

    if row["status"] != "submitted":
        raise HTTPException(
            400,
            f"Nelze zamítnout – aktuální stav: {row['status']}",
        )

    now = datetime.now(timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    await db.execute(
        """
        UPDATE task_completions
        SET
            status = 'rejected',
            reviewed_at = ?,
            review_note = ?
        WHERE id = ?
        """,
        (
            now,
            body.note,
            completion_id,
        ),
    )

    await db.execute(
        """
        INSERT INTO audit_log (action, target_id, detail)
        VALUES ('rejected', ?, ?)
        """,
        (
            completion_id,
            body.note or "",
        ),
    )

    await db.commit()

    return {
        "id": completion_id,
        "status": "rejected",
    }
