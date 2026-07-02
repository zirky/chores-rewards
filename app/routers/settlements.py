from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from datetime import datetime, timezone, date
from collections import defaultdict
import os, io, base64, logging, traceback
import httpx
import qrcode

from app.database import get_db
from app.models import PayoutResponse, RateResponse
from app.auth import require_parent
from app.coingecko import get_btc_rates, czk_to_sats
from app.routers.streak import get_multiplier_factor

router = APIRouter()
logger = logging.getLogger(__name__)

LNBITS_URL       = os.getenv("LNBITS_URL", "https://legend.lnbits.com").rstrip("/")
LNBITS_ADMIN_KEY = os.getenv("LNBITS_ADMIN_KEY", "")

PAYMENT_DESCRIPTION = "Odměna za domácí práce"


# ── Helpers ──────────────────────────────────────────────────────────────────────────────────────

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
    """Schválené, dosud nevyplacené task completions."""
    async with db.execute(
        """
        SELECT tc.id, tc.reward_czk, tc.base_reward_sats, tc.reward_sats,
               date(tc.submitted_at) AS day
        FROM   task_completions tc
        WHERE  tc.child_id  = ?
          AND  tc.status    = 'approved'
          AND  tc.payout_id IS NULL
        ORDER BY tc.submitted_at
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def _approved_streak_bonuses(child_id: int, db) -> list[dict]:
    """Schválené (rodiče), dosud nevyplacené streak bonusy."""
    async with db.execute(
        """
        SELECT id, sats
        FROM   streak_bonuses
        WHERE  child_id = ?
          AND  status   = 'approved'
          AND  payout_id IS NULL
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def _pending_streak_bonuses(child_id: int, db) -> list[dict]:
    """Streak bonusy ve stavu 'pending' — čekají na schválení rodiče."""
    async with db.execute(
        """
        SELECT id, streak_days, sats
        FROM   streak_bonuses
        WHERE  child_id = ?
          AND  status   = 'pending'
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


async def _get_day_counts_from_history(child_id: int, days: set[str], db) -> dict[str, int]:
    """
    Vrátí {day_iso: count} — celkový počet SCHVáLENÝCH úkolů za každý den z celé DB historie.
    Počítá status IN ('approved', 'settled') aby zahrnul i dříve vyplacené dny.
    Multiplikátor tak závisí na skutečném počtu splněných úkolů v daný den,
    nikoli jen na aktuální frontě výplaty.
    """
    if not days:
        return {}
    placeholders = ",".join(["?"] * len(days))
    async with db.execute(
        f"""
        SELECT date(submitted_at) AS day, COUNT(*) AS cnt
        FROM task_completions
        WHERE child_id = ?
          AND status IN ('approved', 'settled')
          AND date(submitted_at) IN ({placeholders})
        GROUP BY day
        """,
        (child_id, *days)
    ) as cur:
        rows = await cur.fetchall()
    return {r["day"]: r["cnt"] for r in rows}


async def _compute_task_sats_with_multiplier(child_id: int, rows: list[dict], db) -> tuple[list[dict], int]:
    """
    Pro každý úkol spočítá finální reward_sats s multiplikátorem per-den.

    tasks_per_day = celkový počet schválených úkolů v daný den (z celé DB historie),
    nikoli jen počet úkolů aktuálně ve frontě k výplatě. Tím je zajištěno:
      - Opozděné schválení úkolu nezmění multiplikátor ostatních úkolů daného dne.
      - Více výplat za stejný den neovliví výsledný faktor.
    """
    unique_days = {r["day"] for r in rows}
    day_counts = await _get_day_counts_from_history(child_id, unique_days, db)

    enriched = []
    total_sats = 0

    for r in rows:
        day = r["day"]
        tasks_per_day = day_counts.get(day, 1)
        factor = await get_multiplier_factor(child_id, tasks_per_day, db)
        base = r["base_reward_sats"] if r["base_reward_sats"] is not None else (r["reward_sats"] or 0)
        final_sats = round(base * factor)
        enriched.append({**r, "final_sats": final_sats, "multiplier_factor": factor, "tasks_per_day": tasks_per_day})
        total_sats += final_sats

    return enriched, total_sats


async def _compute_balance_breakdown(child_id: int, db) -> dict:
    """
    Vrátí rozpad zůstatku pro preview v UI (dětě i rodič).

    Položky:
      approved_base_sats              – čistá schválená částka (bez multiplikátoru)
      estimated_multiplier_bonus_sats – kolik přidá multiplikátor nad base (odhad)
      approved_bonus_sats             – schválené streak bonusy k výplatě
      pending_bonus_sats              – streak bonusy čekající na schválení rodiče
      total_with_multiplier_sats      – vše dohromady (base * faktor + schválené bonusy)
    """
    rows = await _approved_unpaid(child_id, db)
    streak_approved = await _approved_streak_bonuses(child_id, db)
    streak_pending  = await _pending_streak_bonuses(child_id, db)

    base_sats = sum(
        (r["base_reward_sats"] if r["base_reward_sats"] is not None else (r["reward_sats"] or 0))
        for r in rows
    )
    _, task_sats_with_multi = await _compute_task_sats_with_multiplier(child_id, rows, db)
    multiplier_bonus = task_sats_with_multi - base_sats

    approved_bonus_sats = sum(r["sats"] for r in streak_approved)
    pending_bonus_sats  = sum(r["sats"] for r in streak_pending)

    return {
        "approved_base_sats":              base_sats,
        "estimated_multiplier_bonus_sats": multiplier_bonus,
        "approved_bonus_sats":             approved_bonus_sats,
        "pending_bonus_sats":              pending_bonus_sats,
        "total_with_multiplier_sats":      task_sats_with_multi + approved_bonus_sats,
        "pending_count_tasks":             len(rows),
        "pending_count_bonuses_approved":  len(streak_approved),
        "pending_count_bonuses_pending":   len(streak_pending),
        "total_czk":                       round(sum(r["reward_czk"] or 0 for r in rows), 2),
    }


# ── Endpointy ────────────────────────────────────────────────────────────────────────────────────────────

@router.get("/rate", response_model=RateResponse, summary="Aktuální BTC kurz (CZK + USD)")
async def get_rate():
    try:
        rate_czk, rate_usd = await get_btc_rates()
    except Exception as e:
        raise HTTPException(503, f"Nelze načíst kurz: {e}")
    return {"rate_czk_per_btc": rate_czk, "rate_usd_per_btc": rate_usd, "source": "coingecko"}


@router.get(
    "/balance/{child_id}",
    response_model=PayoutResponse,
    summary="Nevyplacený zůstatek dítěte včetně preview multiplikátoru (bez autentizace)",
)
async def get_balance(child_id: int, db=Depends(get_db)):
    """
    Veřejný endpoint — přístupný bez parent tokenu.
    Vrací agrétové součty + preview rozpad pro zobrazeni v UI dítěte:
      - total_sats              → celá částka k výplatě (base * multi + schválené bonusy)
      - approved_base_sats      → Aktuálně schváleno (bez multiplikátoru)
      - estimated_multiplier_bonus_sats → Bonus od multiplikátoru nad base
      - approved_bonus_sats     → Schválené streak bonusy
    """
    await _child_or_404(child_id, db)
    bd = await _compute_balance_breakdown(child_id, db)

    return PayoutResponse(
        id=None,
        child_id=child_id,
        total_sats=bd["total_with_multiplier_sats"],
        total_czk=bd["total_czk"],
        pending_count=bd["pending_count_tasks"] + bd["pending_count_bonuses_approved"],
        status="open",
        approved_base_sats=bd["approved_base_sats"],
        estimated_multiplier_bonus_sats=bd["estimated_multiplier_bonus_sats"],
        approved_bonus_sats=bd["approved_bonus_sats"],
    )


@router.get(
    "/balance-detail/{child_id}",
    summary="Detailní rozpad zůstatku pro rodiče (likvidita peňaženky)",
    dependencies=[Depends(require_parent)]
)
async def get_balance_detail(child_id: int, db=Depends(get_db)):
    """
    Rodičský endpoint — plný rozpad zůstatku pro plánování likvidity:

      approved_base_sats              – Aktuálně schváleno (bez multiplikátoru)
      estimated_multiplier_bonus_sats – Odhad bonusu od multiplikátoru
      approved_bonus_sats             – Schválené streak bonusy (připraveny k výplatě)
      pending_bonus_sats              – Streak bonusy čekající na tvoše schválení
      total_with_multiplier_sats      – Odhad celkem k výplatě (bez pending bonusů)
      total_including_pending_sats    – Odhad celkem včetně pending bonusů (worst case)
    """
    await _child_or_404(child_id, db)
    bd = await _compute_balance_breakdown(child_id, db)

    return {
        "child_id":                       child_id,
        "approved_base_sats":             bd["approved_base_sats"],
        "estimated_multiplier_bonus_sats": bd["estimated_multiplier_bonus_sats"],
        "approved_bonus_sats":            bd["approved_bonus_sats"],
        "pending_bonus_sats":             bd["pending_bonus_sats"],
        "total_with_multiplier_sats":     bd["total_with_multiplier_sats"],
        "total_including_pending_sats":   bd["total_with_multiplier_sats"] + bd["pending_bonus_sats"],
        "total_czk":                      bd["total_czk"],
        "pending_count_tasks":            bd["pending_count_tasks"],
        "pending_count_bonuses_approved": bd["pending_count_bonuses_approved"],
        "pending_count_bonuses_pending":  bd["pending_count_bonuses_pending"],
    }


@router.get(
    "/pending-bonuses/{child_id}",
    summary="Nevyplacené streak bonusy ke schválení rodiče",
    dependencies=[Depends(require_parent)]
)
async def get_pending_bonuses(child_id: int, db=Depends(get_db)):
    """Vrátí streak bonusy ve stavu 'pending' — čekají na schválení rodiče."""
    await _child_or_404(child_id, db)
    async with db.execute(
        """
        SELECT id, streak_days, tasks_per_day, sats, status, run_start, run_end, created_at
        FROM streak_bonuses
        WHERE child_id = ? AND status = 'pending'
        ORDER BY run_start
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.get(
    "/history/{child_id}",
    summary="Historie výplat dítěte (rodič)",
    dependencies=[Depends(require_parent)]
)
async def get_payout_history(child_id: int, db=Depends(get_db)):
    """Vrátí seznam všech provedených výplat pro dané dítě, seřazených od nejnovější."""
    await _child_or_404(child_id, db)
    async with db.execute(
        """
        SELECT id, child_id, total_sats, total_czk, status, payout_method, paid_at
        FROM payouts
        WHERE child_id = ?
        ORDER BY paid_at DESC
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()
    return [dict(r) for r in rows]


@router.post(
    "/pay/{child_id}",
    response_model=PayoutResponse,
    summary="Vyplť dítěti nevyplacený zůstatek (rodič)",
    dependencies=[Depends(require_parent)]
)
async def pay_child(child_id: int, db=Depends(get_db)):
    child = await _child_or_404(child_id, db)
    rows  = await _approved_unpaid(child_id, db)
    streak_rows = await _approved_streak_bonuses(child_id, db)

    if not rows and not streak_rows:
        raise HTTPException(400, "Žádné schválené nevyplacené odměny")

    enriched_rows, task_sats = await _compute_task_sats_with_multiplier(child_id, rows, db)
    streak_sats = sum(r["sats"] for r in streak_rows)
    total_sats = task_sats + streak_sats
    total_czk  = round(sum(r["reward_czk"] or 0 for r in rows), 2)

    ln_address    = child["ln_address"]
    payout_method = child["payout_method"] or "ln_address"
    child_name    = child["name"]
    memo          = f"{PAYMENT_DESCRIPTION} – {child_name}"
    now           = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    print(f"[pay_child] child_id={child_id}, ln_address={ln_address!r}, method={payout_method}, sats={total_sats}, memo={memo!r}", flush=True)

    if ln_address and payout_method == "ln_address":
        try:
            payment_hash = await _pay_ln_address(ln_address, total_sats, memo)
        except Exception as e:
            print(f"[pay_child ERROR] {e}\n{traceback.format_exc()}", flush=True)
            raise HTTPException(502, f"LNbits platba selhala: {e}")
    else:
        try:
            payment_hash  = await _create_lnurl_withdraw(total_sats, memo)
            payout_method = "voucher"
        except Exception as e:
            print(f"[pay_child ERROR voucher] {e}\n{traceback.format_exc()}", flush=True)
            raise HTTPException(502, f"Voucher generování selhalo: {e}")

    async with db.execute(
        """
        INSERT INTO payouts
            (child_id, total_sats, total_czk, status, payout_method,
             ln_address, ln_payment_hash, paid_at)
        VALUES (?, ?, ?, 'paid', ?, ?, ?, ?)
        RETURNING id
        """,
        (child_id, total_sats, total_czk, payout_method, ln_address, payment_hash, now)
    ) as cur:
        payout_id = (await cur.fetchone())["id"]

    if enriched_rows:
        for r in enriched_rows:
            await db.execute(
                """
                UPDATE task_completions
                SET status='settled', settled_at=?, payout_id=?, reward_sats=?
                WHERE id=?
                """,
                (now, payout_id, r["final_sats"], r["id"])
            )

    if streak_rows:
        bonus_ids_ph = ",".join(["?"] * len(streak_rows))
        await db.execute(
            f"UPDATE streak_bonuses SET status='paid', payout_id=? WHERE id IN ({bonus_ids_ph})",
            [payout_id] + [r["id"] for r in streak_rows]
        )

    await db.execute(
        "INSERT INTO audit_log (action, target_id, detail) VALUES ('payout', ?, ?)",
        (payout_id, f"child={child_id}, sats={total_sats}, method={payout_method}, memo={memo!r}")
    )
    await db.commit()

    return PayoutResponse(
        id=payout_id,
        child_id=child_id,
        total_sats=total_sats,
        total_czk=total_czk,
        pending_count=0,
        status="paid",
        ln_payment_hash=payment_hash,
        paid_at=now,
    )


@router.get(
    "/status/{payout_id}",
    summary="Ověření stavu platby v LNbits (rodič)",
    dependencies=[Depends(require_parent)]
)
async def check_payment_status(payout_id: int, db=Depends(get_db)):
    async with db.execute(
        "SELECT id, status, payout_method, ln_payment_hash, paid_at FROM payouts WHERE id=?",
        (payout_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Payout nenalezen")

    payout = dict(row)
    confirmed = None

    if payout["payout_method"] == "ln_address" and payout["ln_payment_hash"]:
        try:
            confirmed = await _check_lnbits_payment(payout["ln_payment_hash"])
        except Exception:
            confirmed = None

        if confirmed is True and payout["status"] != "paid":
            now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
            async with db.execute(
                "UPDATE payouts SET status='paid', paid_at=? WHERE id=?",
                (now, payout_id)
            ):
                pass
            await db.commit()
            payout["status"] = "paid"
            payout["paid_at"] = now

    return {**payout, "lnbits_confirmed": confirmed if payout["payout_method"] == "ln_address" else None}


# ── LNbits helpers ───────────────────────────────────────────────────────────────────────────────────────

async def _pay_ln_address(ln_address: str, amount_sats: int, memo: str) -> str:
    local, domain = ln_address.split("@")
    lnurl_endpoint = f"https://{domain}/.well-known/lnurlp/{local}"

    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.get(lnurl_endpoint)
        r.raise_for_status()
        lnurl_data = r.json()

        min_sendable = lnurl_data.get("minSendable", 1000)
        max_sendable = lnurl_data.get("maxSendable", 10**12)
        callback     = lnurl_data["callback"]

        amount_msat = amount_sats * 1000
        if not (min_sendable <= amount_msat <= max_sendable):
            raise ValueError(
                f"Částka {amount_sats} sats je mimo povolený rozsah "
                f"({min_sendable//1000}–{max_sendable//1000} sats)"
            )

        # comment jde do LNURL callback (zobrazí se příjemci jako komentář k platbě)
        cb_r = await client.get(callback, params={"amount": amount_msat, "comment": memo[:144]})
        cb_r.raise_for_status()
        invoice_data = cb_r.json()
        payment_request = invoice_data["pr"]

        # memo jde do LNbits jako popis odchozí platby (zobrazí se v historii peněženky)
        pay_r = await client.post(
            f"{LNBITS_URL}/api/v1/payments",
            headers={"X-Api-Key": LNBITS_ADMIN_KEY, "Content-Type": "application/json"},
            json={"out": True, "bolt11": payment_request, "memo": memo[:255]},
            timeout=30.0
        )
        pay_r.raise_for_status()
        return pay_r.json().get("payment_hash", "")


async def _create_lnurl_withdraw(amount_sats: int, memo: str) -> str:
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.post(
            f"{LNBITS_URL}/withdraw/api/v1/links",
            headers={"X-Api-Key": LNBITS_ADMIN_KEY, "Content-Type": "application/json"},
            json={
                "title":            memo,
                "min_withdrawable": amount_sats,
                "max_withdrawable": amount_sats,
                "uses":             1,
                "wait_time":        1,
                "is_unique":        True,
            }
        )
        r.raise_for_status()
        data = r.json()
        return data.get("id", "")


async def _check_lnbits_payment(payment_hash: str) -> bool:
    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{LNBITS_URL}/api/v1/payments/{payment_hash}",
            headers={"X-Api-Key": LNBITS_ADMIN_KEY},
        )
        r.raise_for_status()
        return r.json().get("paid", False)


@router.get(
    "/voucher/{payout_id}/qr",
    summary="QR kód pro LNURL-withdraw voucher (rodič)",
    dependencies=[Depends(require_parent)]
)
async def get_voucher_qr(payout_id: int, db=Depends(get_db)):
    async with db.execute(
        "SELECT id, payout_method, ln_payment_hash FROM payouts WHERE id=?",
        (payout_id,)
    ) as cur:
        row = await cur.fetchone()
    if not row:
        raise HTTPException(404, "Payout nenalezen")
    if row["payout_method"] != "voucher":
        raise HTTPException(400, "Tento payout není voucher")

    withdraw_id = row["ln_payment_hash"]

    async with httpx.AsyncClient(timeout=10.0) as client:
        r = await client.get(
            f"{LNBITS_URL}/withdraw/api/v1/links/{withdraw_id}",
            headers={"X-Api-Key": LNBITS_ADMIN_KEY},
        )
        r.raise_for_status()
        link_data = r.json()

    lnurl = link_data.get("lnurl", "")
    if not lnurl:
        raise HTTPException(502, "LNbits nevrátil LNURL")

    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(lnurl.upper())
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode()

    return {"lnurl": lnurl, "qr_png_base64": qr_b64}
