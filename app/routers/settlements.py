from fastapi import APIRouter, Depends, HTTPException
from datetime import datetime, timezone
import os, io, base64, logging, traceback
import httpx
import qrcode

from app.database import get_db
from app.models import PayoutResponse, RateResponse
from app.auth import require_parent
from app.coingecko import get_btc_rates
from app.routers.streak import get_multiplier_factor

router = APIRouter()
logger = logging.getLogger(__name__)

LNBITS_URL = os.getenv("LNBITS_URL", "https://legend.lnbits.com").rstrip("/")
LNBITS_ADMIN_KEY = os.getenv("LNBITS_ADMIN_KEY", "")

PAYMENT_DESCRIPTION = "Odměna za domácí práce"
SATS_PER_BTC = 100_000_000


# ── Helpers ──────────────────────────────────────────────────────────────────────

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
        FROM task_completions tc
        WHERE tc.child_id = ?
          AND tc.status = 'approved'
          AND tc.payout_id IS NULL
        ORDER BY tc.submitted_at
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()

    return [dict(r) for r in rows]


async def _approved_streak_bonuses(child_id: int, db) -> list[dict]:
    """Schválené rodičem, dosud nevyplacené streak bonusy."""
    async with db.execute(
        """
        SELECT id, sats
        FROM streak_bonuses
        WHERE child_id = ?
          AND status = 'approved'
          AND payout_id IS NULL
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()

    return [dict(r) for r in rows]


async def _pending_streak_bonuses(child_id: int, db) -> list[dict]:
    """Streak bonusy čekající na schválení rodiče."""
    async with db.execute(
        """
        SELECT id, streak_days, sats
        FROM streak_bonuses
        WHERE child_id = ?
          AND status = 'pending'
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()

    return [dict(r) for r in rows]


async def _get_day_counts_from_history(
    child_id: int,
    days: set[str],
    db,
) -> dict[str, int]:
    """
    Vrátí počet schválených nebo již vyplacených úkolů pro jednotlivé dny.

    Použití celé historie znamená, že se multiplikátor pro konkrétní den
    nezměnil jen proto, že se jedna část úkolů vyplatila dříve než druhá.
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


async def _compute_task_sats_with_multiplier(
    child_id: int,
    rows: list[dict],
    db,
) -> tuple[list[dict], int]:
    """
    Spočítá výsledné sats každého schváleného úkolu.

    Multiplikátor se určí samostatně pro každý den podle počtu všech
    schválených a vyplacených úkolů daného dítěte v daný den.
    """
    unique_days = {r["day"] for r in rows}
    day_counts = await _get_day_counts_from_history(child_id, unique_days, db)

    enriched = []
    total_sats = 0

    for row in rows:
        day = row["day"]
        tasks_per_day = day_counts.get(day, 1)

        factor = await get_multiplier_factor(
            child_id,
            tasks_per_day,
            db,
        )

        base_sats = (
            row["base_reward_sats"]
            if row["base_reward_sats"] is not None
            else (row["reward_sats"] or 0)
        )

        final_sats = round(base_sats * factor)

        enriched.append({
            **row,
            "final_sats": final_sats,
            "multiplier_factor": factor,
            "tasks_per_day": tasks_per_day,
        })

        total_sats += final_sats

    return enriched, total_sats


async def _sats_to_czk(amount_sats: int) -> float:
    """
    Přepočítá sats na aktuální přibližnou hodnotu v Kč.

    Kurz je získán z CoinGecko přes existující get_btc_rates().
    Výsledek je orientační; při každém volání může být jiný podle BTC/CZK.
    """
    if amount_sats <= 0:
        return 0.0

    try:
        rate_czk_per_btc, _ = await get_btc_rates()
    except Exception as exc:
        logger.warning(
            "Nelze načíst BTC/CZK kurz pro %s sats: %s",
            amount_sats,
            exc,
        )
        raise HTTPException(
            status_code=503,
            detail=f"Nelze načíst aktuální BTC/CZK kurz: {exc}",
        )

    return round((amount_sats / SATS_PER_BTC) * rate_czk_per_btc, 2)


async def _compute_balance_breakdown(child_id: int, db) -> dict:
    """
    Vrátí rozpad zůstatku pro UI dítěte i rodiče.

    approved_base_sats:
        Základ schválených odměn bez multiplikátoru.

    estimated_multiplier_bonus_sats:
        Rozdíl mezi základem a částkou po aplikování denních multiplikátorů.

    approved_bonus_sats:
        Schválené streak bonusy, které budou součástí nejbližší výplaty.

    pending_bonus_sats:
        Bonusy čekající na schválení; nejsou součástí vyplatitelného salda.

    total_with_multiplier_sats:
        Výsledná vyplatitelná částka v sats:
        base × multiplikátor + schválené streak bonusy.

    total_czk:
        Aktuální orientační hodnota celého total_with_multiplier_sats v Kč.
    """
    rows = await _approved_unpaid(child_id, db)
    streak_approved = await _approved_streak_bonuses(child_id, db)
    streak_pending = await _pending_streak_bonuses(child_id, db)

    base_sats = sum(
        (
            row["base_reward_sats"]
            if row["base_reward_sats"] is not None
            else (row["reward_sats"] or 0)
        )
        for row in rows
    )

    _, task_sats_with_multi = await _compute_task_sats_with_multiplier(
        child_id,
        rows,
        db,
    )

    multiplier_bonus_sats = task_sats_with_multi - base_sats
    approved_bonus_sats = sum(row["sats"] for row in streak_approved)
    pending_bonus_sats = sum(row["sats"] for row in streak_pending)

    total_sats = task_sats_with_multi + approved_bonus_sats
    total_czk = await _sats_to_czk(total_sats)

    return {
        "approved_base_sats": base_sats,
        "estimated_multiplier_bonus_sats": multiplier_bonus_sats,
        "approved_bonus_sats": approved_bonus_sats,
        "pending_bonus_sats": pending_bonus_sats,
        "total_with_multiplier_sats": total_sats,
        "total_czk": total_czk,
        "pending_count_tasks": len(rows),
        "pending_count_bonuses_approved": len(streak_approved),
        "pending_count_bonuses_pending": len(streak_pending),
    }


# ── API endpointy ───────────────────────────────────────────────────────────────

@router.get(
    "/rate",
    response_model=RateResponse,
    summary="Aktuální BTC kurz (CZK + USD)",
)
async def get_rate():
    try:
        rate_czk, rate_usd = await get_btc_rates()
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Nelze načíst kurz: {exc}",
        )

    return {
        "rate_czk_per_btc": rate_czk,
        "rate_usd_per_btc": rate_usd,
        "source": "coingecko",
    }


@router.get(
    "/balance/{child_id}",
    response_model=PayoutResponse,
    summary="Nevyplacený zůstatek dítěte včetně multiplikátoru",
)
async def get_balance(child_id: int, db=Depends(get_db)):
    """
    Veřejný endpoint pro dětský pohled.

    total_sats obsahuje:
    - schválené odměny po denním multiplikátoru,
    - schválené streak bonusy.

    total_czk je aktuální přibližná hodnota této celkové sat částky v Kč.
    """
    await _child_or_404(child_id, db)
    balance = await _compute_balance_breakdown(child_id, db)

    return PayoutResponse(
        id=None,
        child_id=child_id,
        total_sats=balance["total_with_multiplier_sats"],
        total_czk=balance["total_czk"],
        pending_count=(
            balance["pending_count_tasks"]
            + balance["pending_count_bonuses_approved"]
        ),
        status="open",
        approved_base_sats=balance["approved_base_sats"],
        estimated_multiplier_bonus_sats=balance[
            "estimated_multiplier_bonus_sats"
        ],
        approved_bonus_sats=balance["approved_bonus_sats"],
    )


@router.get(
    "/balance-detail/{child_id}",
    summary="Detailní rozpad zůstatku dítěte pro rodiče",
    dependencies=[Depends(require_parent)],
)
async def get_balance_detail(child_id: int, db=Depends(get_db)):
    """
    Rodičský endpoint pro plánování likvidity.

    total_including_pending_sats obsahuje také streak bonusy, které rodič
    ještě neschválil. Není to aktuálně vyplatitelná částka.
    """
    await _child_or_404(child_id, db)
    balance = await _compute_balance_breakdown(child_id, db)

    return {
        "child_id": child_id,
        "approved_base_sats": balance["approved_base_sats"],
        "estimated_multiplier_bonus_sats": balance[
            "estimated_multiplier_bonus_sats"
        ],
        "approved_bonus_sats": balance["approved_bonus_sats"],
        "pending_bonus_sats": balance["pending_bonus_sats"],
        "total_with_multiplier_sats": balance["total_with_multiplier_sats"],
        "total_including_pending_sats": (
            balance["total_with_multiplier_sats"]
            + balance["pending_bonus_sats"]
        ),
        "total_czk": balance["total_czk"],
        "pending_count_tasks": balance["pending_count_tasks"],
        "pending_count_bonuses_approved": balance[
            "pending_count_bonuses_approved"
        ],
        "pending_count_bonuses_pending": balance[
            "pending_count_bonuses_pending"
        ],
    }


@router.get(
    "/pending-bonuses/{child_id}",
    summary="Nevyplacené streak bonusy ke schválení rodiče",
    dependencies=[Depends(require_parent)],
)
async def get_pending_bonuses(child_id: int, db=Depends(get_db)):
    """Vrátí streak bonusy ve stavu pending."""
    await _child_or_404(child_id, db)

    async with db.execute(
        """
        SELECT id, streak_days, tasks_per_day, sats, status,
               run_start, run_end, created_at
        FROM streak_bonuses
        WHERE child_id = ?
          AND status = 'pending'
        ORDER BY run_start
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()

    return [dict(row) for row in rows]


@router.get(
    "/history/{child_id}",
    summary="Historie výplat dítěte",
    dependencies=[Depends(require_parent)],
)
async def get_payout_history(child_id: int, db=Depends(get_db)):
    """Vrátí všechny výplaty dítěte, od nejnovější."""
    await _child_or_404(child_id, db)

    async with db.execute(
        """
        SELECT id, child_id, total_sats, total_czk, status,
               payout_method, paid_at
        FROM payouts
        WHERE child_id = ?
        ORDER BY paid_at DESC
        """,
        (child_id,)
    ) as cur:
        rows = await cur.fetchall()

    return [dict(row) for row in rows]


@router.post(
    "/pay/{child_id}",
    response_model=PayoutResponse,
    summary="Vyplať dítěti nevyplacený zůstatek",
    dependencies=[Depends(require_parent)],
)
async def pay_child(child_id: int, db=Depends(get_db)):
    """
    Vytvoří a odešle Lightning platbu nebo jednorázový LNURL-withdraw voucher.

    Do payoutu se uloží stejná sat částka, která šla do Lightningu, a její
    aktuální orientační hodnota v Kč v okamžiku výplaty.
    """
    child = await _child_or_404(child_id, db)
    rows = await _approved_unpaid(child_id, db)
    streak_rows = await _approved_streak_bonuses(child_id, db)

    if not rows and not streak_rows:
        raise HTTPException(400, "Žádné schválené nevyplacené odměny")

    enriched_rows, task_sats = await _compute_task_sats_with_multiplier(
        child_id,
        rows,
        db,
    )

    streak_sats = sum(row["sats"] for row in streak_rows)
    total_sats = task_sats + streak_sats
    total_czk = await _sats_to_czk(total_sats)

    ln_address = child["ln_address"]
    payout_method = child["payout_method"] or "ln_address"
    child_name = child["name"]
    memo = f"{PAYMENT_DESCRIPTION} – {child_name}"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    logger.info(
        "Payout: child_id=%s, method=%s, sats=%s",
        child_id,
        payout_method,
        total_sats,
    )

    if ln_address and payout_method == "ln_address":
        try:
            payment_hash = await _pay_ln_address(
                ln_address,
                total_sats,
                memo,
            )
        except Exception as exc:
            logger.exception(
                "LNbits Lightning Address payment failed for child_id=%s",
                child_id,
            )
            raise HTTPException(
                502,
                f"LNbits platba selhala: {exc}",
            )
    else:
        try:
            payment_hash = await _create_lnurl_withdraw(
                total_sats,
                memo,
            )
            payout_method = "voucher"
        except Exception as exc:
            logger.exception(
                "LNbits voucher creation failed for child_id=%s",
                child_id,
            )
            raise HTTPException(
                502,
                f"Voucher generování selhalo: {exc}",
            )

    async with db.execute(
        """
        INSERT INTO payouts
            (
                child_id,
                total_sats,
                total_czk,
                status,
                payout_method,
                ln_address,
                ln_payment_hash,
                paid_at
            )
        VALUES (?, ?, ?, 'paid', ?, ?, ?, ?)
        RETURNING id
        """,
        (
            child_id,
            total_sats,
            total_czk,
            payout_method,
            ln_address,
            payment_hash,
            now,
        )
    ) as cur:
        payout_id = (await cur.fetchone())["id"]

    for row in enriched_rows:
        await db.execute(
            """
            UPDATE task_completions
            SET status = 'settled',
                settled_at = ?,
                payout_id = ?,
                reward_sats = ?
            WHERE id = ?
            """,
            (
                now,
                payout_id,
                row["final_sats"],
                row["id"],
            )
        )

    if streak_rows:
        bonus_ids_placeholders = ",".join(["?"] * len(streak_rows))

        await db.execute(
            f"""
            UPDATE streak_bonuses
            SET status = 'paid',
                payout_id = ?
            WHERE id IN ({bonus_ids_placeholders})
            """,
            [payout_id, *[row["id"] for row in streak_rows]],
        )

    await db.execute(
        """
        INSERT INTO audit_log (action, target_id, detail)
        VALUES ('payout', ?, ?)
        """,
        (
            payout_id,
            (
                f"child={child_id}, sats={total_sats}, "
                f"czk={total_czk}, method={payout_method}, memo={memo!r}"
            ),
        ),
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
    summary="Ověření stavu platby v LNbits",
    dependencies=[Depends(require_parent)],
)
async def check_payment_status(payout_id: int, db=Depends(get_db)):
    async with db.execute(
        """
        SELECT id, status, payout_method, ln_payment_hash, paid_at
        FROM payouts
        WHERE id = ?
        """,
        (payout_id,)
    ) as cur:
        row = await cur.fetchone()

    if not row:
        raise HTTPException(404, "Payout nenalezen")

    payout = dict(row)
    confirmed = None

    if payout["payout_method"] == "ln_address" and payout["ln_payment_hash"]:
        try:
            confirmed = await _check_lnbits_payment(
                payout["ln_payment_hash"]
            )
        except Exception:
            logger.exception(
                "Nelze ověřit stav LNbits platby %s",
                payout_id,
            )
            confirmed = None

        if confirmed is True and payout["status"] != "paid":
            now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

            await db.execute(
                """
                UPDATE payouts
                SET status = 'paid', paid_at = ?
                WHERE id = ?
                """,
                (now, payout_id),
            )

            await db.commit()
            payout["status"] = "paid"
            payout["paid_at"] = now

    return {
        **payout,
        "lnbits_confirmed": (
            confirmed
            if payout["payout_method"] == "ln_address"
            else None
        ),
    }


# ── LNbits helpers ──────────────────────────────────────────────────────────────

async def _pay_ln_address(
    ln_address: str,
    amount_sats: int,
    memo: str,
) -> str:
    local, domain = ln_address.split("@", 1)
    lnurl_endpoint = f"https://{domain}/.well-known/lnurlp/{local}"

    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(lnurl_endpoint)
        response.raise_for_status()
        lnurl_data = response.json()

        min_sendable = lnurl_data.get("minSendable", 1000)
        max_sendable = lnurl_data.get("maxSendable", 10**12)
        callback = lnurl_data["callback"]

        amount_msat = amount_sats * 1000

        if not min_sendable <= amount_msat <= max_sendable:
            raise ValueError(
                f"Částka {amount_sats} sats je mimo povolený rozsah "
                f"({min_sendable // 1000}–{max_sendable // 1000} sats)"
            )

        callback_params = {"amount": amount_msat}

        comment_allowed = int(lnurl_data.get("commentAllowed") or 0)
        if comment_allowed > 0:
            callback_params["comment"] = memo[:comment_allowed]

        callback_response = await client.get(
            callback,
            params=callback_params,
        )
        callback_response.raise_for_status()

        invoice_data = callback_response.json()

        logger.warning(
            "LNURL callback response for %s, amount_msat=%s: %s",
            ln_address,
            amount_msat,
            invoice_data,
        )

        if invoice_data.get("status") == "ERROR":
            raise ValueError(
                "LNURL callback vrátil chybu: "
                f"{invoice_data.get('reason', 'neznámá chyba')}"
            )

        payment_request = invoice_data.get("pr")

        if not payment_request:
            raise ValueError(
                "LNURL callback nevrátil BOLT11 fakturu "
                f"(chybí 'pr'): {invoice_data}"
            )

        payment_response = await client.post(
            f"{LNBITS_URL}/api/v1/payments",
            headers={
                "X-Api-Key": LNBITS_ADMIN_KEY,
                "Content-Type": "application/json",
            },
            json={
                "out": True,
                "bolt11": payment_request,
                "memo": memo[:255],
            },
            timeout=30.0,
        )
        payment_response.raise_for_status()

        return payment_response.json().get("payment_hash", "")


async def _create_lnurl_withdraw(
    amount_sats: int,
    memo: str,
) -> str:
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(
            f"{LNBITS_URL}/withdraw/api/v1/links",
            headers={
                "X-Api-Key": LNBITS_ADMIN_KEY,
                "Content-Type": "application/json",
            },
            json={
                "title": memo,
                "min_withdrawable": amount_sats,
                "max_withdrawable": amount_sats,
                "uses": 1,
                "wait_time": 1,
                "is_unique": True,
            },
        )
        response.raise_for_status()

        return response.json().get("id", "")


async def _check_lnbits_payment(payment_hash: str) -> bool:
    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(
            f"{LNBITS_URL}/api/v1/payments/{payment_hash}",
            headers={"X-Api-Key": LNBITS_ADMIN_KEY},
        )
        response.raise_for_status()

        return response.json().get("paid", False)


@router.get(
    "/voucher/{payout_id}/qr",
    summary="QR kód pro LNURL-withdraw voucher",
    dependencies=[Depends(require_parent)],
)
async def get_voucher_qr(payout_id: int, db=Depends(get_db)):
    async with db.execute(
        """
        SELECT id, payout_method, ln_payment_hash
        FROM payouts
        WHERE id = ?
        """,
        (payout_id,)
    ) as cur:
        row = await cur.fetchone()

    if not row:
        raise HTTPException(404, "Payout nenalezen")

    if row["payout_method"] != "voucher":
        raise HTTPException(400, "Tento payout není voucher")

    withdraw_id = row["ln_payment_hash"]

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.get(
            f"{LNBITS_URL}/withdraw/api/v1/links/{withdraw_id}",
            headers={"X-Api-Key": LNBITS_ADMIN_KEY},
        )
        response.raise_for_status()
        link_data = response.json()

    lnurl = link_data.get("lnurl", "")

    if not lnurl:
        raise HTTPException(502, "LNbits nevrátil LNURL")

    qr = qrcode.QRCode(box_size=6, border=2)
    qr.add_data(lnurl.upper())
    qr.make(fit=True)

    image = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    qr_b64 = base64.b64encode(buffer.getvalue()).decode()

    return {
        "lnurl": lnurl,
        "qr_png_base64": qr_b64,
    }
