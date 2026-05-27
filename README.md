# chores-rewards

Domácí checklist odměn pro děti s Lightning Network payoutem přes LNbits.

## Co to dělá

- Dítě označí domácí práci jako splněnou
- Rodič zkontroluje a schválí (nebo zamítne) po zadání PINu
- Každý týden rodič uzavře období a vygeneruje LNbits LNURL-withdraw voucher
- Dítě voucher uplatní v Lightning peněžence přes QR kód

## Technický stack

- **Backend**: Python 3.11, FastAPI, SQLite (aiosqlite)
- **Frontend**: Vue 3 (bude přidán v dalším commitu)
- **Payout**: LNbits Withdraw extension (LNURL-withdraw voucher)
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
│   └── routers/
│       ├── tasks.py         # Endpointy pro domácí práce
│       ├── completions.py   # Endpointy pro splnění úkolů
│       ├── settlements.py   # Týdenní uzávěrka + LNbits payout
│       └── auth.py          # Přihlášení rodiče
├── data/                    # SQLite databáze (Docker volume)
├── sql/
│   └── init.sql             # Inicializační SQL schéma
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## Bezpečnost

- Rodičovský PIN je uložen jako argon2id hash
- LNbits API klíč je pouze v `.env` (nikdy v kódu)
- Citlivé akce (schválení, payout, změna odměn) vyžadují platný session token
- Lockout po 5 neúspěšných pokusech o PIN na 10 minut
- Audit log pro všechny citlivé akce

## Verze

**MVP v0.1** – pouze backend skeleton. Frontend bude přidán v dalším commitu.
