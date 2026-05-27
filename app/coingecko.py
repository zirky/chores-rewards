import httpx
import logging
from datetime import datetime, timedelta
from app.database import get_db

logger = logging.getLogger(__name__)

COINGECKO_URL = "https://api.coingecko.com/api/v3/simple/price"
CACHE_TTL_MINUTES = 60  # kurz cachovat 1 hodinu


async def get_btc_czk_rate() -> float:
    """
    Vrátí aktuální kurz BTC/CZK.
    Nejdříve zkusí cache v DB (platnou max 60 minut),
    při vypršení nebo chybě zavolá CoinGecko API.
    """
    async with get_db() as db:
        # Zkontroluj cache
        cutoff = (datetime.utcnow() - timedelta(minutes=CACHE_TTL_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
        row = await db.execute_fetchone(
            "SELECT rate_czk FROM btc_rate_cache WHERE fetched_at >= ? ORDER BY fetched_at DESC LIMIT 1",
            (cutoff,)
        )
        if row:
            logger.info(f"BTC/CZK kurz z cache: {row['rate_czk']}")
            return float(row["rate_czk"])

    # Cache vypršela nebo prázdná -- voláme CoinGecko
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(
                COINGECKO_URL,
                params={"ids": "bitcoin", "vs_currencies": "czk"}
            )
            resp.raise_for_status()
            data = resp.json()
            rate = float(data["bitcoin"]["czk"])

        # Ulož do cache
        async with get_db() as db:
            await db.execute(
                "INSERT INTO btc_rate_cache (rate_czk) VALUES (?)",
                (rate,)
            )
            await db.commit()

        logger.info(f"BTC/CZK kurz z CoinGecko: {rate}")
        return rate

    except Exception as e:
        logger.error(f"CoinGecko API chyba: {e}")
        # Fallback: použij poslední známý kurz z DB i když vypršel
        async with get_db() as db:
            row = await db.execute_fetchone(
                "SELECT rate_czk FROM btc_rate_cache ORDER BY fetched_at DESC LIMIT 1"
            )
            if row:
                logger.warning(f"Používám zastaralý kurz jako fallback: {row['rate_czk']}")
                return float(row["rate_czk"])
        raise RuntimeError("Nepodařilo se získat BTC/CZK kurz a cache je prázdná")


def czk_to_sats(czk_amount: float, rate_czk_per_btc: float) -> int:
    """
    Přepočítá CZK na satoshi.
    1 BTC = 100_000_000 sats
    sats = (czk / rate) * 100_000_000
    """
    if rate_czk_per_btc <= 0:
        raise ValueError("Neplatný kurz BTC/CZK")
    sats = (czk_amount / rate_czk_per_btc) * 100_000_000
    return max(1, round(sats))  # minimálně 1 sat
