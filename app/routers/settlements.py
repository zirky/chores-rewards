from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone
import os
import httpx

from app.database import get_db
from app.models import PayoutResponse, RateResponse
from app.auth import require_parent
from app.coingecko import get_btc_czk_rate, czk_to_sats

router = APIRouter()

LNBITS_URL = os.getenv("LNBITS_URL", "https://legend.lnbits.com")
LNBITS_ADMIN_KEY = os.getenv("LNBITS_ADMIN_KEY", "")


# ── Helpers ──────────────────────────────────────────────────────────────────

async def _child_or_404(child_id: int, db):
    async with db.execute(
        "SELECT id, name, active, payout_method, ln_address FROM children WHERE id=?",
        (child_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Dítě nenalezeno")
    return row


async def _approved_unpaid(child_id: int, db) -> list[dict]:
    """Vrátí schválené a dosud nevyplacené completions."""
    async with db.execute(
        """
        SELECT tc.id, tc.reward_czk, tc.reward_sats
        FROM task_completions tc
        WHERE tc.child_id = ?
          AND tc.status   = 'approved'
          AND tc.payout_id IS NULL
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


# ── Endpointy ─────────────────────────────────────────────────────────────────

@router.get("/rate", response_model=RateResponse, summary="Aktuální BTC/CZK kurz")
async def get_rate():
    """Veřejný endpoint – nepotřebuje auth. Vrací kurz + zdroj (cache/coingecko)."""
    try:
        rate = await get_btc_czk_rate()
    except Exception as e:
        raise HTTPException(503, f"Nelze načíst kurz: {e}")
    return {"rate_czk_per_btc": rate, "source": "coingecko"}


@router.get(
    "/balance/{child_id}",
    response_model=PayoutResponse,
    summary="Nevyplacený zůstatek dítěte (rodič)",
    dependencies=[Depends(require_parent)]
)
async def get_balance(child_id: int, db=Depends(get_db)):
    """Součet schválených a dosud nevyplacených completions."""
    child = await _child_or_404(child_id, db)
    rows  = await _approved_unpaid(child_id, db)

    total_sats = sum(r["reward_sats"] or 0 for r in rows)
    total_czk  = sum(r["reward_czk"]  or 0 for r in rows)

    return PayoutResponse(
        id=None,
        child_id=child_id,
        total_sats=total_sats,
        total_czk=round(total_czk, 2),
        pending_count=len(rows),
        status="open",
    )


@router.post(
    "/pay/{child_id}",
    response_model=PayoutResponse,
    summary="Vyplať dítěti nevyplacený zůstatek (rodič)",
    dependencies=[Depends(require_parent)]
)
async def pay_child(child_id: int, db=Depends(get_db)):
    """
    Postup:
    1. Načte všechna schválená + nevyplacená completions.
    2. Pokud dítě má ln_address → pošle platbu přes LNbits lnaddress/pay.
       Fallback (payout_method='voucher' nebo ln_address None) → LNURL-withdraw voucher.
    3. Vytvoří záznam v tabulce payouts a označí completions jako settled.
    """
    child = await _child_or_404(child_id, db)
    rows  = await _approved_unpaid(child_id, db)

    if not rows:
        raise HTTPException(400, "Žádné schválené nevyplacené odměny")

    total_sats = sum(r["reward_sats"] or 0 for r in rows)
    total_czk  = sum(r["reward_czk"]  or 0 for r in rows)
    ln_address = child["ln_address"]
    now        = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    payment_hash = None
    payout_method = child["payout_method"] if child["payout_method"] else "ln_address"

    if ln_address and payout_method == "ln_address":
        # ── Přímá platba na Lightning adresu ──────────────────────────────────
        try:
            payment_hash = await _pay_ln_address(ln_address, total_sats)
        except Exception as e:
            raise HTTPException(502, f"LNbits platba selhala: {e}")
        status = "paid"
    else:
        # ── LNURL-withdraw voucher (fallback) ────────────────────────────────
        try:
            payment_hash = await _create_lnurl_withdraw(total_sats, child["name"])
        except Exception as e:
            raise HTTPException(502, f"Voucher generování selhalo: {e}")
        payout_method = "voucher"
        status = "paid"

    # Ulož payout záznam
    async with db.execute(
        """
        INSERT INTO payouts
            (child_id, total_sats, total_czk, status, payout_method, ln_address, ln_payment_hash, paid_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        RETURNING id
        """,
        (child_id, total_sats, round(total_czk, 2), status,
         payout_method, ln_address, payment_hash, now)
    ) as cur:
        payout_row = await cur.fetchone()
    payout_id = payout_row["id"]

    # Označ completions jako settled
    ids_placeholder = ",".join(["?"] * len(rows))
    completion_ids  = [r["id"] for r in rows]
    await db.execute(
        f"UPDATE task_completions SET status='settled', settled_at=?, payout_id=? WHERE id IN ({ids_placeholder})",
        [now, payout_id] + completion_ids
    )

    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('payout', ?, ?)",
        (payout_id, f"child={child_id}, sats={total_sats}, method={payout_method}")
    )
    await db.commit()

    return PayoutResponse(
        id=payout_id,
        child_id=child_id,
        total_sats=total_sats,
        total_czk=round(total_czk, 2),
        pending_count=0,
        status=status,
        ln_payment_hash=payment_hash,
        paid_at=now,
    )


@router.get(
    "/history/{child_id}",
    summary="Historie výplat dítěte (rodič)",
    dependencies=[Depends(require_parent)]
)
async def payout_history(child_id: int, db=Depends(get_db)):
    await _child_or_404(child_id, db)
    async with db.execute(
        """
        SELECT id, child_id, total_sats, total_czk, status,
               payout_method, ln_payment_hash, created_at, paid_at
        FROM payouts
        WHERE child_id = ?
        ORDER BY created_at DESC
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


# ── LNbits helpers ────────────────────────────────────────────────────────────

async def _pay_ln_address(ln_address: str, amount_sats: int) -> str:
    """
    Odešle platbu na Lightning adresu (LNURL-pay / LN adresu) přes LNbits.
    Vrátí payment_hash.
    """
    if not LNBITS_ADMIN_KEY:
        raise ValueError("LNBITS_ADMIN_KEY není nastavený v .env")

    headers = {"X-Api-Key": LNBITS_ADMIN_KEY, "Content-Type": "application/json"}

    # Krok 1: resolve LNURL/LN address → invoice
    async with httpx.AsyncClient(timeout=15) as client:
        resolve = await client.post(
            f"{LNBITS_URL}/api/v1/lnurlscan/{ln_address}",
            headers=headers
        )
        resolve.raise_for_status()
        lnurl_data = resolve.json()

        # Krok 2: generuj invoice z callback URL
        callback = lnurl_data["callback"]
        amount_msat = amount_sats * 1000
        invoice_resp = await client.get(
            callback,
            params={"amount": amount_msat},
            headers=headers
        )
        invoice_resp.raise_for_status()
        bolt11 = invoice_resp.json()["pr"]

        # Krok 3: zaplať invoice
        pay_resp = await client.post(
            f"{LNBITS_URL}/api/v1/payments",
            headers=headers,
            json={"out": True, "bolt11": bolt11}
        )
        pay_resp.raise_for_status()
        return pay_resp.json().get("payment_hash", "")


async def _create_lnurl_withdraw(amount_sats: int, child_name: str) -> str:
    """
    Vytvoří LNURL-withdraw voucher přes LNbits withdraw extension.
    Vrátí withdraw ID (uložíme jako payment_hash).
    """
    if not LNBITS_ADMIN_KEY:
        raise ValueError("LNBITS_ADMIN_KEY není nastavený v .env")

    headers = {"X-Api-Key": LNBITS_ADMIN_KEY, "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.post(
            f"{LNBITS_URL}/withdraw/api/v1/links",
            headers=headers,
            json={
                "title": f"Odmena {child_name}",
                "min_withdrawable": amount_sats,
                "max_withdrawable": amount_sats,
                "uses": 1,
                "wait_time": 1,
                "is_unique": True,
            }
        )
        resp.raise_for_status()
        return resp.json().get("id", "")
