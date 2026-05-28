# chores-rewards

Domácí checklist odměn pro děti s Lightning Network payoutem přes LNbits.

## Co to dělá

- Dítě označí domácí práci jako splněnou
- Rodič zkontroluje a schválí (nebo zamtne) po zadání PINu
- Rodič kdykoliv vybere dítě a zadá výplatu – systém sečte všechny schválené a dosud nevyplacené odměny
- Odměny jsou v CZK, přepočteny na BTC dle aktuálního kurzu (CoinGecko) a zaslány přímo na Lightning adresu dítěte
- Bez fixního týdenního okna – možená po 5, 7 i 14 dnech

## Technický stack

- **Backend**: Python 3.11, FastAPI, SQLite (aiosqlite)
- **Frontend**: Vue 3 (`frontend/`)
- **Payout**: přímý Lightning address payout přes LNbits `/api/v1/payments`; LNURL-withdraw voucher jako fallback (dítě bez ln_address)
- **Kurz BTC/CZK**: CoinGecko public API s cachováním
- **Prostředí**: Docker + docker-compose, lokální domácí síť

## Spuštění

```bash
cp .env.example .env
# Vyplň hodnoty v .env
docker compose up -d
```

Aplikace bude dostupná na `http://localhost:8000` nebo `http://<IP-počítače>:8000` z jiných zařízení v domácí síti.

## Struktura projektu

```
chores-rewards/
├── app/
│   ├── main.py              # FastAPI app entry point
│   ├── database.py          # SQLite připojení a inicializace
│   ├── models.py            # Pydantic schémata
│   ├── auth.py              # PIN ověření a session tokeny
│   ├── coingecko.py         # CoinGecko kurz BTC/CZK s cachováním
│   └── routers/
│       ├── tasks.py         # Endpointy pro domácí práce
│       ├── completions.py   # Endpointy pro splnění úkolů
│       ├── settlements.py   # Výplata nevyplacených odměn (payout per dítě)
│       └── auth.py          # Parenť session + PIN ověření
├── frontend/                # Vue 3 frontend
├── data/                    # SQLite databáze (Docker volume)
├── sql/
│   └── init.sql             # Inicializační SQL schéma
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## Workflow dítě → rodič → výplata

1. Dítě označí úkol jako splněný → status `submitted`
2. Rodič zadá PIN a schválí nebo zamtne → status `approved` nebo `rejected`
3. Rodič vybere dítě a klikne "Vyplatit odměnu"
4. Systém sečte všechny `approved` nevyplacené položky, získá kurz z CoinGecko, odposlé Lightning platbu na adresu dítěte přes LNbits
5. Completions označena jako `settled`, výplata zapsána do tabulky `payouts`

## Bezpečnost

- Rodičovský PIN je uložen jako argon2id hash
- LNbits API klíč je pouze v `.env` (nikdy v kódu)
- PIN se používá **pouze** pro citlivé akce: schválení, výplata, úprava odměn – **ne pro login**
- Session token pro přístup do rodičovského režimu
- Lockout po 5 neúspěšných pokusech o PIN na 10 minut
- Audit log pro všechny citlivé akce

## Verze

**MVP v0.2** – backend + Vue 3 frontend. Payout přes přímou Lightning adresu (LNbits), otevřená sumarizace nevyplacených odměn per dítě.
