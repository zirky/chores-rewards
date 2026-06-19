from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone, date, timedelta

from app.database import get_db
from app.models import CompletionCreate, CompletionReview, CompletionResponse
from app.auth import require_parent
from app.coingecko import get_btc_czk_rate, czk_to_sats
from app.routers.streak import (
    maybe_close_previous_month, compute_streaks_in_month,
    get_approved_days_in_month, get_milestones_achieved,
    get_multiplier_factor, close_month_bonuses
)

router = APIRouter()


def _week_bounds(d: date):
    """Vrati (pondeli, nedele) tydne obsahujiciho datum d (ISO tyden)."""
    monday = d - timedelta(days=d.weekday())
    sunday = monday + timedelta(days=6)
    return monday, sunday


@router.post("", summary="Dite nahlasi splneni ukolu")
async def submit_completion(
    body: CompletionCreate,
    db=Depends(get_db)
):
    async with db.execute(
        "SELECT id FROM children WHERE id=? AND active=1", (body.child_id,)
    ) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, "Dite nenalezeno")

    async with db.execute(
        "SELECT id, daily_limit, weekly_limit FROM tasks WHERE id=? AND active=1", (body.task_id,)
    ) as cur:
        task = await cur.fetchone()
    if not task:
        raise HTTPException(404, "Ukol nenalezen nebo neni aktivni")

    today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # --- Denni limit ---
    daily_limit = task["daily_limit"] if task["daily_limit"] is not None else 1
    if daily_limit > 0:
        async with db.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM task_completions
            WHERE child_id = ? AND task_id = ?
              AND date(submitted_at) = ?
              AND status != 'rejected'
            """,
            (body.child_id, body.task_id, today_str)
        ) as cur:
            row = await cur.fetchone()
        if row["cnt"] >= daily_limit:
            limit_label = f"{daily_limit}x" if daily_limit > 1 else "jednou"
            raise HTTPException(
                429,
                f"Tento ukol lze dnes splnit nejvyse {limit_label}. Zkus to zitra!"
            )

    # --- Tydenni limit ---
    weekly_limit = task["weekly_limit"] if task["weekly_limit"] is not None else 0
    if weekly_limit > 0:
        today = datetime.now(timezone.utc).date()
        monday, sunday = _week_bounds(today)
        async with db.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM task_completions
            WHERE child_id = ? AND task_id = ?
              AND date(submitted_at) >= ?
              AND date(submitted_at) <= ?
              AND status != 'rejected'
            """,
            (body.child_id, body.task_id, monday.isoformat(), sunday.isoformat())
        ) as cur:
            row = await cur.fetchone()
        if row["cnt"] >= weekly_limit:
            limit_label = f"{weekly_limit}x" if weekly_limit > 1 else "jednou"
            raise HTTPException(
                429,
                f"Tento ukol lze tento tyden splnit nejvyse {limit_label}. Zkus to pristi tyden!"
            )

    async with db.execute(
        "INSERT INTO task_completions (child_id, task_id, status) VALUES (?, ?, 'submitted')",
        (body.child_id, body.task_id)
    ) as cur:
        completion_id = cur.lastrowid
    await db.commit()
    return {"id": completion_id, "status": "submitted"}


@router.get("/pending", summary="Rodic: seznam cekajicich na schvaleni",
            dependencies=[Depends(require_parent)])
async def get_pending(db=Depends(get_db)):
    async with db.execute(
        """
        SELECT tc.id, tc.child_id, tc.task_id, t.title AS task_title,
               c.name AS child_name,
               t.reward_czk, tc.status, tc.submitted_at,
               tc.reviewed_at, tc.review_note
        FROM task_completions tc
        JOIN tasks t ON t.id = tc.task_id
        JOIN children c ON c.id = tc.child_id
        WHERE tc.status = 'submitted'
        ORDER BY tc.submitted_at
        """
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.get("/history/{child_id}", summary="Historie splnenych ukolu ditete (verejne)")
async def get_history(child_id: int, db=Depends(get_db)):
    async with db.execute(
        "SELECT id FROM children WHERE id=?", (child_id,)
    ) as cur:
        if not await cur.fetchone():
            raise HTTPException(404, "Dite nenalezeno")

    async with db.execute(
        """
        SELECT tc.id, tc.child_id, tc.task_id, t.title AS task_title,
               tc.status, tc.reward_czk, tc.reward_sats, tc.rate_czk_per_btc,
               tc.submitted_at, tc.reviewed_at, tc.review_note, tc.settled_at, tc.payout_id
        FROM task_completions tc
        JOIN tasks t ON t.id = tc.task_id
        WHERE tc.child_id = ?
        ORDER BY tc.submitted_at DESC
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def _write_streak_bonuses_for_closed_runs(child_id: int, db):
    """Spolecna logika: zapise bonusy za vsechny uzavrene runy v aktualnim mesici."""
    today = date.today()
    approved_days = await get_approved_days_in_month(child_id, today.year, today.month, db)
    runs = compute_streaks_in_month(approved_days, today.year, today.month, up_to_day=today)
    month_key = f"{today.year:04d}-{today.month:02d}"

    for run in runs:
        if not run["closed"]:
            continue
        run_start_str = run["start"].isoformat()
        milestones = await get_milestones_achieved(child_id, run["days"], db)
        for m in milestones:
            async with db.execute(
                """
                SELECT COUNT(*) FROM streak_bonuses
                WHERE child_id = ? AND month_key = ? AND run_start = ? AND streak_days = ?
                """,
                (child_id, month_key, run_start_str, m["days"])
            ) as cur:
                exists = (await cur.fetchone())[0]
            if not exists:
                factor = await get_multiplier_factor(child_id, run["last_day_count"], db)
                sats = round(m["base_sats"] * factor)
                await db.execute(
                    """
                    INSERT INTO streak_bonuses
                        (child_id, streak_days, avg_per_day, sats, status, month_key, run_start, run_end)
                    VALUES (?, ?, ?, ?, 'pending', ?, ?, ?)
                    """,
                    (child_id, m["days"], float(run["last_day_count"]), sats,
                     month_key, run_start_str, run["end"].isoformat())
                )
    await db.commit()


@router.patch("/{completion_id}/approve", summary="Rodic: schvali ukol",
              dependencies=[Depends(require_parent)])
async def approve_completion(
    completion_id: int,
    body: CompletionReview,
    db=Depends(get_db)
):
    async with db.execute(
        """
        SELECT tc.id, tc.status, tc.child_id, tc.submitted_at, t.reward_czk
        FROM task_completions tc
        JOIN tasks t ON t.id = tc.task_id
        WHERE tc.id = ?
        """,
        (completion_id,)
    ) as cur:
        row = await cur.fetchone()

    if not row:
        raise HTTPException(404, "Completion nenalezeno")
    if row["status"] != "submitted":
        raise HTTPException(400, f"Nelze schvalit – aktualni stav: {row['status']}")

    try:
        rate = await get_btc_czk_rate()
        reward_sats = czk_to_sats(row["reward_czk"], rate)
    except Exception as e:
        raise HTTPException(503, f"Nepodarilo se ziskat BTC kurz: {e}")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        """
        UPDATE task_completions
        SET status='approved', reviewed_at=?, review_note=?,
            reward_czk=?, rate_czk_per_btc=?, reward_sats=?
        WHERE id=?
        """,
        (now, body.note, row["reward_czk"], rate, reward_sats, completion_id)
    )
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('approved', ?, ?)",
        (completion_id, f"rate={rate}, sats={reward_sats}")
    )
    await db.commit()

    child_id = row["child_id"]
    submitted_date = date.fromisoformat(row["submitted_at"][:10])
    await maybe_close_previous_month(child_id, submitted_date, db)
    await _write_streak_bonuses_for_closed_runs(child_id, db)

    return {
        "id": completion_id,
        "status": "approved",
        "reward_czk": row["reward_czk"],
        "rate_czk_per_btc": rate,
        "reward_sats": reward_sats
    }


@router.patch("/{completion_id}/reject", summary="Rodic: zamitne ukol",
              dependencies=[Depends(require_parent)])
async def reject_completion(
    completion_id: int,
    body: CompletionReview,
    db=Depends(get_db)
):
    async with db.execute(
        "SELECT id, status FROM task_completions WHERE id=?", (completion_id,)
    ) as cur:
        row = await cur.fetchone()

    if not row:
        raise HTTPException(404, "Completion nenalezeno")
    if row["status"] != "submitted":
        raise HTTPException(400, f"Nelze zamitnou – aktualni stav: {row['status']}")

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    await db.execute(
        "UPDATE task_completions SET status='rejected', reviewed_at=?, review_note=? WHERE id=?",
        (now, body.note, completion_id)
    )
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('rejected', ?, ?)",
        (completion_id, body.note or "")
    )
    await db.commit()
    return {"id": completion_id, "status": "rejected"}
