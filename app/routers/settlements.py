import os
import httpx
from fastapi import APIRouter, Depends, HTTPException
from aiosqlite import Connection

from app.database import get_db
from app.models import SettlementOut
from app.auth import require_parent

router = APIRouter()

LNBITS_URL      = os.getenv("LNBITS_URL", "")
LNBITS_ADMIN_KEY = os.getenv("LNBITS_ADMIN_KEY", "")


@router.get("/{week_key}", response_model=SettlementOut, summary="Souhrn týdne (rodič)")
async def get_settlement(
    week_key: str,
    child_id: int,
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    # Spočítej potenciální odměnu ze schválených, nevyplacených splnění
    async with db.execute(
        """
        SELECT COALESCE(SUM(t.reward_sats), 0) as total
        FROM task_completions tc
        JOIN tasks t ON t.id = tc.task_id
        WHERE tc.child_id=? AND tc.week_key=? AND tc.status='approved'
        """,
        (child_id, week_key),
    ) as cur:
        row = await cur.fetchone()
    total_sats = row["total"]

    # Zkontroluj, zda settlement již existuje
    async with db.execute(
        "SELECT * FROM weekly_settlements WHERE child_id=? AND week_key=?",
        (child_id, week_key),
    ) as cur:
        settlement = await cur.fetchone()

    if settlement:
        return SettlementOut(
            id=settlement["id"],
            child_id=child_id,
            week_key=week_key,
            total_sats=settlement["total_sats"],
            status=settlement["status"],
            voucher_url=settlement["voucher_url"],
            paid_at=settlement["paid_at"],
        )

    return SettlementOut(
        id=None,
        child_id=child_id,
        week_key=week_key,
        total_sats=total_sats,
        status="open",
    )


@router.post("/{week_key}/pay", summary="Vyplatit týden – vygenerovat LNbits voucher (rodič)")
async def pay_settlement(
    week_key: str,
    child_id: int,
    token: str = Depends(require_parent),
    db: Connection = Depends(get_db),
):
    # Ochrana před dvojím vyplacením
    async with db.execute(
        "SELECT status FROM weekly_settlements WHERE child_id=? AND week_key=?",
        (child_id, week_key),
    ) as cur:
        existing = await cur.fetchone()
    if existing and existing["status"] == "paid":
        raise HTTPException(status_code=400, detail="Tento týden již byl vyplacen.")

    # Spočítej odměnu
    async with db.execute(
        """
        SELECT tc.id, t.reward_sats
        FROM task_completions tc
        JOIN tasks t ON t.id = tc.task_id
        WHERE tc.child_id=? AND tc.week_key=? AND tc.status='approved'
        """,
        (child_id, week_key),
    ) as cur:
        completions = await cur.fetchall()

    if not completions:
        raise HTTPException(status_code=400, detail="Žádné schválené splnění pro tento týden.")

    total_sats = sum(c["reward_sats"] for c in completions)
    completion_ids = [c["id"] for c in completions]

    # Načti jméno dítěte pro popis voucheru
    async with db.execute("SELECT name FROM children WHERE id=?", (child_id,)) as cur:
        child = await cur.fetchone()
    child_name = child["name"] if child else f"child_{child_id}"

    # Vytvoř LNURL-withdraw voucher přes LNbits API
    if not LNBITS_URL or not LNBITS_ADMIN_KEY:
        raise HTTPException(status_code=500, detail="LNbits není nakonfigurován. Zkontroluj .env soubor.")

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.post(
                f"{LNBITS_URL}/withdraw/api/v1/links",
                headers={"X-Api-Key": LNBITS_ADMIN_KEY},
                json={
                    "title": f"Odměna {child_name} {week_key}",
                    "min_withdrawable": total_sats,
                    "max_withdrawable": total_sats,
                    "uses": 1,
                    "wait_time": 1,
                    "is_unique": True,
                },
            )
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Chyba při komunikaci s LNbits: {exc}")

    lnurl       = data.get("lnurl") or data.get("id", "")
    payout_ref  = data.get("id", "")

    # Ulož settlement
    await db.execute(
        """
        INSERT INTO weekly_settlements (child_id, week_key, total_sats, status, payout_ref, voucher_url, paid_at)
        VALUES (?, ?, ?, 'paid', ?, ?, datetime('now'))
        ON CONFLICT(child_id, week_key) DO UPDATE SET
            status='paid', payout_ref=excluded.payout_ref,
            voucher_url=excluded.voucher_url, paid_at=excluded.paid_at
        """,
        (child_id, week_key, total_sats, payout_ref, lnurl),
    )

    # Označit splnění jako settled
    for cid in completion_ids:
        await db.execute(
            "UPDATE task_completions SET status='settled', settled_at=datetime('now') WHERE id=?",
            (cid,),
        )

    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('payout_sent', ?, ?)",
        (child_id, f"{total_sats} sats / {week_key} / ref:{payout_ref}"),
    )
    await db.commit()

    return {
        "status": "paid",
        "week_key": week_key,
        "total_sats": total_sats,
        "voucher_url": lnurl,
        "payout_ref": payout_ref,
    }
