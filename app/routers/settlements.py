import os
import httpx
from fastapi import APIRouter, Depends, HTTPException

from app.database import get_db
from app.models import PayoutResponse, RateResponse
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


@router.get(
    "/balance/{child_id}",
    response_model=PayoutResponse,
    summary="Nevyplacený zůstatek dítěte (rodič)",
    dependencies=[Depends(require_parent)],
)
async def get_open_balance(child_id: int, db=Depends(get_db)):
    """
    Vrátí součet všech schválených a dosud nevyplacených odměn pro dané dítě.
    Nezávislé na týdnu – bere vše od poslední výplaty.
    """
    async with db.execute(
        """
        SELECT
            COALESCE(SUM(reward_sats), 0) AS total_sats,
            COALESCE(SUM(reward_czk),  0) AS total_czk,
            COUNT(*)                      AS pending_count
        FROM task_completions
        WHERE child_id = ? AND status = 'approved'
        """,
        (child_id,),
    ) as cur:
        totals = await cur.fetchone()

    return {
        "id": None,
        "child_id": child_id,
        "total_sats": totals["total_sats"] or 0,
        "total_czk": round(totals["total_czk"] or 0, 2),
        "pending_count": totals["pending_count"] or 0,
        "status": "open",
        "ln_payment_hash": None,
        "paid_at": None,
    }


@router.post(
    "/pay/{child_id}",
    summary="Výplata nevyplaceného zůstatku (rodič)",
    dependencies=[Depends(require_parent)],
)
async def pay_child(child_id: int, db=Depends(get_db)):
    """
    Vyplatí všechny schválené a dosud nevyplacené odměny daného dítěte.
    Preferuje přímý Lightning address payout přes LNbits /api/v1/payments.
    Pokud dítě nemá ln_address, použije LNURL-withdraw voucher jako fallback.
    """
    # Načti dítě – potřebujeme ln_address a payout_method
    async with db.execute(
        "SELECT id, name, ln_address, payout_method FROM children WHERE id = ? AND active = 1",
        (child_id,),
    ) as cur:
        child = await cur.fetchone()
    if not child:
        raise HTTPException(404, "Dítě nenalezeno")

    # Načti všechny nevyplacené schválené completions
    async with db.execute(
        """
        SELECT id, reward_sats, reward_czk
        FROM task_completions
        WHERE child_id = ? AND status = 'approved'
        """,
        (child_id,),
    ) as cur:
        completions = await cur.fetchall()

    if not completions:
        raise HTTPException(400, "Žádné schválené odměny k vyplacení")

    total_sats = sum(c["reward_sats"] or 0 for c in completions)
    total_czk  = round(sum(c["reward_czk"] or 0 for c in completions), 2)

    if total_sats <= 0:
        raise HTTPException(
            400,
            "Celková částka je 0 sats – zkontrolujte, zda jsou úkoly schváleny s kurzem.",
        )

    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    ln_payment_hash = None
    payout_info     = None

    if LNBITS_URL and LNBITS_ADMIN_KEY:
        ln_address     = child["ln_address"]
        use_ln_address = bool(ln_address)

        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                if use_ln_address:
                    # --- Přímý Lightning address payout ---
                    # Krok 1: resolve LNURL-pay z Lightning adresy
                    user, domain = ln_address.split("@")
                    lnurl_resp = await client.get(
                        f"https://{domain}/.well-known/lnurlp/{user}"
                    )
                    lnurl_resp.raise_for_status()
                    callback = lnurl_resp.json()["callback"]

                    # Krok 2: získej invoice od příjemce
                    amount_msat = total_sats * 1000
                    inv_resp = await client.get(callback, params={"amount": amount_msat})
                    inv_resp.raise_for_status()
                    invoice = inv_resp.json()["pr"]

                    # Krok 3: zaplať přes LNbits
                    pay_resp = await client.post(
                        f"{LNBITS_URL}/api/v1/payments",
                        headers={"X-Api-Key": LNBITS_ADMIN_KEY},
                        json={"out": True, "bolt11": invoice},
                    )
                    pay_resp.raise_for_status()
                    ln_payment_hash = pay_resp.json().get("payment_hash")
                    payout_info = f"ln_address:{ln_address} hash:{ln_payment_hash}"

                else:
                    # --- Fallback: LNURL-withdraw voucher ---
                    resp = await client.post(
                        f"{LNBITS_URL}/withdraw/api/v1/links",
                        headers={"X-Api-Key": LNBITS_ADMIN_KEY},
                        json={
                            "title": f"Odměna {child['name']}",
                            "min_withdrawable": total_sats,
                            "max_withdrawable": total_sats,
                            "uses": 1,
                            "wait_time": 1,
                            "is_unique": True,
                        },
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    ln_payment_hash = data.get("id")  # voucher ID jako reference
                    payout_info = f"voucher_fallback id:{ln_payment_hash}"

        except Exception as e:
            raise HTTPException(502, f"LNbits / Lightning chyba: {e}")
    else:
        payout_info = f"LNBITS_NOT_CONFIGURED:{total_sats}sats"

    # Ulož payout záznam
    async with db.execute(
        """
        INSERT INTO payouts
            (child_id, total_sats, total_czk, status, ln_payment_hash, paid_at)
        VALUES (?, ?, ?, 'paid', ?, ?)
        """,
        (child_id, total_sats, total_czk, ln_payment_hash, now),
    ) as cur:
        payout_id = cur.lastrowid

    # Označ completions jako settled
    completion_ids = [c["id"] for c in completions]
    placeholders   = ",".join("?" * len(completion_ids))
    await db.execute(
        f"UPDATE task_completions SET status='settled', settled_at=? WHERE id IN ({placeholders})",
        [now] + completion_ids,
    )
    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('payout_sent', ?, ?)",
        (payout_id, f"{total_sats} sats / {total_czk} CZK | {payout_info}"),
    )
    await db.commit()

    return {
        "id": payout_id,
        "child_id": child_id,
        "total_sats": total_sats,
        "total_czk": total_czk,
        "pending_count": len(completion_ids),
        "status": "paid",
        "ln_payment_hash": ln_payment_hash,
        "paid_at": now,
    }


@router.get(
    "/history/{child_id}",
    summary="Historie výplat dítěte (rodič)",
    dependencies=[Depends(require_parent)],
)
async def payout_history(child_id: int, db=Depends(get_db)):
    """Vrátí seznam všech minulých výplat pro dané dítě."""
    async with db.execute(
        """
        SELECT id, child_id, total_sats, total_czk, status, ln_payment_hash, paid_at
        FROM payouts
        WHERE child_id = ?
        ORDER BY paid_at DESC
        """,
        (child_id,),
    ) as cur:
        rows = await cur.fetchall()
    return [
        {
            "id": r["id"],
            "child_id": r["child_id"],
            "total_sats": r["total_sats"],
            "total_czk": r["total_czk"],
            "status": r["status"],
            "ln_payment_hash": r["ln_payment_hash"],
            "paid_at": r["paid_at"],
        }
        for r in rows
    ]
