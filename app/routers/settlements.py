import os
import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.database import get_db
from app.models import SettlementResponse, RateResponse
from app.auth import require_parent
from app.coingecko import get_btc_czk_rate

router = APIRouter()

LNBITS_URL       = os.getenv("LNBITS_URL", "")
LNBITS_ADMIN_KEY = os.getenv("LNBITS_ADMIN_KEY", "")


@router.get("/rate", response_model=RateResponse, summary="Aktuální BTC/CZK kurz")
async def current_rate():
    """Vrátí aktuální BTC/CZK kurz (z cache nebo CoinGecko)."""
    try:
        rate = await get_btc_czk_rate()
        return {"rate_czk_per_btc": rate, "source": "coingecko"}
    except Exception as e:
        raise HTTPException(503, f"Kurz nedostupný: {e}")


@router.get("/{week_key}", response_model=SettlementResponse,
            summary="Souhrn týdne (rodič)",
            dependencies=[Depends(require_parent)])
async def get_settlement(
    week_key: str,
    child_id: int,
    db=Depends(get_db)
):
    # Součet schválených a nevyáplacených odměn
    async with db.execute(
        """
        SELECT
            COALESCE(SUM(reward_sats), 0) AS total_sats,
            COALESCE(SUM(reward_czk), 0)  AS total_czk
        FROM task_completions
        WHERE child_id=? AND week_key=? AND status IN ('approved', 'settled')
        """,
        (child_id, week_key)
    ) as cur:
        totals = await cur.fetchone()

    # Existující settlement záznam (pokud už byl vyplacen)
    async with db.execute(
        "SELECT * FROM weekly_settlements WHERE child_id=? AND week_key=?",
        (child_id, week_key)
    ) as cur:
        settlement = await cur.fetchone()

    if settlement:
        return dict(settlement)

    return {
        "id": None,
        "child_id": child_id,
        "week_key": week_key,
        "total_sats": totals["total_sats"] or 0,
        "total_czk": round(totals["total_czk"] or 0, 2),
        "status": "open",
        "voucher_url": None,
        "paid_at": None
    }


@router.post("/{week_key}/pay", summary="Týenní výplata (rodič)",
             dependencies=[Depends(require_parent)])
async def pay_settlement(
    week_key: str,
    child_id: int,
    db=Depends(get_db)
):
    # Zkontroluj duplicitu
    async with db.execute(
        "SELECT id, status FROM weekly_settlements WHERE child_id=? AND week_key=?",
        (child_id, week_key)
    ) as cur:
        existing = await cur.fetchone()

    if existing and existing["status"] == "paid":
        raise HTTPException(400, "Tento týden byl již vyplacen")

    # Spočítej nesettled odměny
    async with db.execute(
        """
        SELECT id, reward_sats, reward_czk
        FROM task_completions
        WHERE child_id=? AND week_key=? AND status='approved'
        """,
        (child_id, week_key)
    ) as cur:
        completions = await cur.fetchall()

    if not completions:
        raise HTTPException(400, "Žádné schválené odměny k vyplacení")

    total_sats = sum(c["reward_sats"] or 0 for c in completions)
    total_czk  = sum(c["reward_czk"]  or 0 for c in completions)

    if total_sats <= 0:
        raise HTTPException(400, "Total sats je 0 - nevíme kurz? Zkuste schválit úkoly znovu.")

    # Vytvoř LNbits LNURL-withdraw voucher
    voucher_url = None
    payout_ref  = None

    if LNBITS_URL and LNBITS_ADMIN_KEY:
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{LNBITS_URL}/withdraw/api/v1/links",
                    headers={"X-Api-Key": LNBITS_ADMIN_KEY},
                    json={
                        "title": f"Odměna {week_key}",
                        "min_withdrawable": total_sats,
                        "max_withdrawable": total_sats,
                        "uses": 1,
                        "wait_time": 1,
                        "is_unique": True
                    }
                )
                resp.raise_for_status()
                data = resp.json()
                payout_ref  = data.get("id")
                voucher_url = data.get("lnurl") or data.get("voucher_url")
        except Exception as e:
            raise HTTPException(502, f"LNbits chyba: {e}")
    else:
        voucher_url = f"LNBITS_NOT_CONFIGURED:{total_sats}sats"

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    # Ulož settlement
    async with db.execute(
        """
        INSERT INTO weekly_settlements
            (child_id, week_key, total_sats, total_czk, status, payout_ref, voucher_url, paid_at)
        VALUES (?, ?, ?, ?, 'paid', ?, ?, ?)
        ON CONFLICT(child_id, week_key) DO UPDATE SET
            status='paid', payout_ref=excluded.payout_ref,
            voucher_url=excluded.voucher_url, paid_at=excluded.paid_at
        """,
        (child_id, week_key, total_sats, round(total_czk, 2), payout_ref, voucher_url, now)
    ) as cur:
        settlement_id = cur.lastrowid

    # Oznacit completions jako settled
    completion_ids = [c["id"] for c in completions]
    placeholders = ",".join("?" * len(completion_ids))
    await db.execute(
        f"UPDATE task_completions SET status='settled', settled_at=? WHERE id IN ({placeholders})",
        [now] + completion_ids
    )
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('payout_sent', ?, ?)",
        (settlement_id, f"{total_sats} sats / {round(total_czk,2)} CZK")
    )
    await db.commit()

    return {
        "week_key": week_key,
        "child_id": child_id,
        "total_sats": total_sats,
        "total_czk": round(total_czk, 2),
        "status": "paid",
        "voucher_url": voucher_url
    }
