
"""
SOLANA AUTO BOT PRO
Paper trading only.
No wallet, private keys or real transactions.
"""

import asyncio
import sqlite3
import time
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

DB = "paper_trading.db"

START_CASH_USD = 50.0
POSITION_USD = 5.0
MAX_POSITIONS = 10

MIN_LIQUIDITY_USD = 12000
MIN_VOLUME_1H_USD = 2500
MIN_VOLUME_5M_USD = 250
MIN_TXNS_5M = 3

STOP_LOSS = 0.04
TAKE_PROFIT = 0.07

POLL_SECONDS_EMPTY = 1
POLL_SECONDS_ACTIVE = 5

SESSION_HOURS = 12
COOLDOWN_SECONDS = 300
MAX_PRICE_AGE_SECONDS = 90

app = FastAPI(title="SOLANA AUTO BOT PRO")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

running = False
worker = None
last_error = None
logs = []
price_cache = {}
cooldowns = {}

last_scan = {
    "pairs_received": 0,
    "eligible": 0,
    "updated": None
}


def now():
    return datetime.now(timezone.utc).isoformat()


def log(message):
    logs.append(f"{now()} {message}")
    del logs[:-100]


def db_conn():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row

    db.execute("""
        CREATE TABLE IF NOT EXISTS state (
            id INTEGER PRIMARY KEY,
            cash REAL NOT NULL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS positions (
            token TEXT PRIMARY KEY,
            symbol TEXT,
            entry REAL,
            usd REAL,
            opened TEXT
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            time TEXT,
            symbol TEXT,
            action TEXT,
            price REAL,
            usd REAL,
            pnl REAL,
            token TEXT
        )
    """)

    columns = {
        row["name"]
        for row in db.execute(
            "PRAGMA table_info(trades)"
        ).fetchall()
    }

    if "token" not in columns:
        db.execute(
            "ALTER TABLE trades ADD COLUMN token TEXT"
        )

    db.execute(
        "INSERT OR IGNORE INTO state(id,cash) VALUES(1,?)",
        (START_CASH_USD,)
    )

    db.commit()
    return db


def number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def score_pair(item):
    token_data = item.get("baseToken") or {}
    token = token_data.get("address")
    symbol = token_data.get("symbol", "UNKNOWN")

    price = number(item.get("priceUsd"))
    liquidity = number(
        (item.get("liquidity") or {}).get("usd")
    )

    volume = item.get("volume") or {}
    vol1h = number(volume.get("h1"))
    vol5m = number(volume.get("m5"))

    changes = item.get("priceChange") or {}
    change5m = number(changes.get("m5"))
    change1h = number(changes.get("h1"))

    txns = item.get("txns") or {}
    tx5m = txns.get("m5") or {}

    buys = number(tx5m.get("buys"))
    sells = number(tx5m.get("sells"))
    total_txns = buys + sells

    if not token or price <= 0:
        return None

    if liquidity < MIN_LIQUIDITY_USD:
        return None

    if vol1h < MIN_VOLUME_1H_USD:
        return None

    if vol5m < MIN_VOLUME_5M_USD:
        return None

    if total_txns < MIN_TXNS_5M:
        return None

    if change5m < -1.5 or change5m > 5.0:
        return None

    if change1h <= 0 or change1h > 20:
        return None

    if buys <= sells:
        return None

    if vol1h > liquidity * 1.5:
        return None

    age_ms = number(item.get("pairCreatedAt"))

    if age_ms:
        age_minutes = (
            time.time() * 1000 - age_ms
        ) / 60000

        if age_minutes < 20:
            return None

    score = (
        min(change5m, 3) * 2
        + min(change1h, 10) * 0.4
        + min(vol1h / max(liquidity, 1), 1) * 3
        + min(buys / max(sells, 1), 3) * 2
    )

    return {
        "token": token,
        "symbol": symbol,
        "price": price,
        "score": score
    }


async def fetch_open_token_prices(client, tokens):
    unique = list(dict.fromkeys(tokens))

    for start in range(0, len(unique), 30):
        batch = unique[start:start + 30]

        if not batch:
            continue

        addresses = ",".join(batch)

        url = (
            "https://api.dexscreener.com"
            "/tokens/v1/solana/" + addresses
        )

        try:
            response = await client.get(url)
            response.raise_for_status()

            pairs = response.json()

            if not isinstance(pairs, list):
                continue

            for item in pairs:
                token_data = item.get("baseToken") or {}
                token = token_data.get("address")
                price = number(item.get("priceUsd"))

                if token in batch and price > 0:
                    old = price_cache.get(token)

                    liquidity = number(
                        (item.get("liquidity") or {}).get("usd")
                    )

                    if (
                        old is None
                        or liquidity >= old.get("liquidity", 0)
                    ):
                        price_cache[token] = {
                            "price": price,
                            "symbol": token_data.get(
                                "symbol", "UNKNOWN"
                            ),
                            "liquidity": liquidity,
                            "updated": time.monotonic()
                        }

        except Exception as exc:
            log(
                "Aggiornamento prezzi posizioni: "
                + str(exc)[:180]
            )


async def fetch_pairs(client):
    url = (
        "https://api.dexscreener.com"
        "/latest/dex/search/?q=SOL"
    )

    response = await client.get(url)
    response.raise_for_status()

    data = response.json()
    received = data.get("pairs", [])

    candidates = []
    seen = set()

    for item in received:
        if item.get("chainId") != "solana":
            continue

        scored = score_pair(item)

        token_data = item.get("baseToken") or {}
        token = token_data.get("address")
        price = number(item.get("priceUsd"))

        if token and price > 0:
            liquidity = number(
                (item.get("liquidity") or {}).get("usd")
            )

            old = price_cache.get(token)

            if (
                old is None
                or liquidity >= old.get("liquidity", 0)
            ):
                price_cache[token] = {
                    "price": price,
                    "symbol": token_data.get(
                        "symbol", "UNKNOWN"
                    ),
                    "liquidity": liquidity,
                    "updated": time.monotonic()
                }

        if scored and token not in seen:
            seen.add(token)
            candidates.append(scored)

    candidates.sort(
        key=lambda p: p["score"],
        reverse=True
    )

    return candidates, len(received)


def record_trade(
    db, symbol, action, price, usd, pnl, token
):
    db.execute("""
        INSERT INTO trades
        (time, symbol, action, price, usd, pnl, token)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        now(), symbol, action, price, usd, pnl, token
    ))


def get_positions(db):
    rows = db.execute("""
        SELECT token, symbol, entry, usd, opened
        FROM positions
        ORDER BY opened, token
    """).fetchall()

    result = []

    for row in rows:
        entry = float(row["entry"])
        invested = float(row["usd"])

        latest = price_cache.get(row["token"])

        fresh = (
            latest is not None
            and time.monotonic() - latest["updated"]
            <= MAX_PRICE_AGE_SECONDS
        )

        current = (
            float(latest["price"])
            if fresh else entry
        )

        value = invested * current / entry
        pnl = value - invested

        result.append({
            "open": True,
            "token": row["symbol"],
            "symbol": row["symbol"],
            "address": row["token"],
            "entry": round(entry, 12),
            "price": round(current, 12),
            "usd": round(invested, 4),
            "amount": round(value, 4),
            "pnl": round(pnl, 4),
            "pnl_pct": round(
                (current / entry - 1) * 100, 3
            ),
            "price_fresh": fresh,
            "opened": row["opened"]
        })

    return result


def get_snapshot(db):
    cash = float(
        db.execute(
            "SELECT cash FROM state WHERE id=1"
        ).fetchone()["cash"]
    )

    positions = get_positions(db)

    equity = cash + sum(
        p["amount"] for p in positions
    )

    profit = equity - START_CASH_USD
    roi = profit / START_CASH_USD * 100

    return cash, equity, profit, roi, positions


def recent_events(db):
    rows = db.execute("""
        SELECT id, time, symbol, action, price,
               usd, pnl, token
        FROM trades
        ORDER BY id DESC
        LIMIT 50
    """).fetchall()

    return [
        dict(row) for row in reversed(rows)
    ]


async def trading_loop():
    global running, last_error, last_scan

    db = db_conn()
    session_start = time.monotonic()
    scan_number = 0
    next_scan = time.monotonic()

    log("Motore paper trading avviato.")
    log("Ricerca adattiva: 1s senza trade, 5s con trade.")

    try:
        async with httpx.AsyncClient(
            timeout=20,
            headers={"User-Agent": "SolanaAutoBotPro/1.0"}
        ) as client:

            while running:

                if (
                    time.monotonic() - session_start
                    >= SESSION_HOURS * 3600
                ):
                    log(
                        "Sessione terminata. "
                        "Posizioni conservate."
                    )
                    running = False
                    break

                try:
                    # 1. Aggiorna i prezzi delle posizioni aperte.
                    open_rows = db.execute(
                        "SELECT * FROM positions"
                    ).fetchall()

                    open_tokens = [
                        row["token"] for row in open_rows
                    ]

                    await fetch_open_token_prices(
                        client, open_tokens
                    )

                    # 2. Ricerca nuove opportunità.
                    pairs, received = await fetch_pairs(client)
                    scan_number += 1

                    last_scan = {
                        "pairs_received": received,
                        "eligible": len(pairs),
                        "updated": now()
                    }

                    cash = float(
                        db.execute(
                            "SELECT cash FROM state WHERE id=1"
                        ).fetchone()["cash"]
                    )

                    # 3. Gestione delle posizioni e vendite.
                    open_rows = db.execute(
                        "SELECT * FROM positions"
                    ).fetchall()

                    for pos in open_rows:
                        latest = price_cache.get(pos["token"])

                        if latest is None:
                            continue

                        age = (
                            time.monotonic()
                            - latest["updated"]
                        )

                        if age > MAX_PRICE_AGE_SECONDS:
                            continue

                        entry = float(pos["entry"])
                        current = float(latest["price"])

                        if entry <= 0 or current <= 0:
                            continue

                        change = current / entry - 1
                        reason = None

                        if change <= -STOP_LOSS:
                            reason = "STOP_LOSS"

                        elif change >= TAKE_PROFIT:
                            reason = "TAKE_PROFIT"

                        if reason:
                            invested = float(pos["usd"])
                            pnl = invested * change
                            returned = max(0, invested + pnl)

                            cash += returned

                            record_trade(
                                db,
                                pos["symbol"],
                                "SELL_SIMULATED_" + reason,
                                current,
                                invested,
                                pnl,
                                pos["token"]
                            )

                            db.execute(
                                "DELETE FROM positions WHERE token=?",
                                (pos["token"],)
                            )

                            cooldowns[pos["token"]] = (
                                time.monotonic()
                                + COOLDOWN_SECONDS
                            )

                            log(
                                f"VENDITA {pos['symbol']} "
                                f"{reason} · P/L {pnl:+.2f} USD"
                            )

                    db.execute(
                        "UPDATE state SET cash=? WHERE id=1",
                        (cash,)
                    )
                    db.commit()

                    # 4. Calcolo degli slot disponibili.
                    active_rows = db.execute(
                        "SELECT token FROM positions"
                    ).fetchall()

                    open_tokens = {
                        row["token"] for row in active_rows
                    }

                    # 5. Acquisto simulato delle opportunità valide.
                    for pair in pairs:

                        if len(open_tokens) >= MAX_POSITIONS:
                            break

                        if cash < POSITION_USD:
                            break

                        token = pair["token"]

                        if token in open_tokens:
                            continue

                        if (
                            cooldowns.get(token, 0)
                            > time.monotonic()
                        ):
                            continue

                        cursor = db.execute("""
                            INSERT OR IGNORE INTO positions
                            (token, symbol, entry, usd, opened)
                            VALUES (?, ?, ?, ?, ?)
                        """, (
                            token,
                            pair["symbol"],
                            pair["price"],
                            POSITION_USD,
                            now()
                        ))

                        if cursor.rowcount != 1:
                            continue

                        record_trade(
                            db,
                            pair["symbol"],
                            "BUY_SIMULATED",
                            pair["price"],
                            POSITION_USD,
                            0,
                            token
                        )

                        cash -= POSITION_USD
                        open_tokens.add(token)

                        log(
                            f"ACQUISTO {pair['symbol']} "
                            f"${POSITION_USD:.2f} · "
                            f"Score {pair['score']:.2f}"
                        )

                    db.execute(
                        "UPDATE state SET cash=? WHERE id=1",
                        (cash,)
                    )
                    db.commit()

                    if (
                        scan_number == 1
                        or scan_number % 6 == 0
                    ):
                        log(
                            f"Scansione {scan_number}: "
                            f"{received} coppie, "
                            f"{len(pairs)} segnali validi, "
                            f"{len(open_tokens)}/{MAX_POSITIONS} posizioni."
                        )

                    last_error = None

                except Exception as exc:
                    last_error = str(exc)[:300]
                    log("ERRORE SCANSIONE: " + last_error)

                # 6. Intervallo dinamico in base ai trade aperti.
                active_count = db.execute(
                    "SELECT COUNT(*) FROM positions"
                ).fetchone()[0]

                interval = (
                    POLL_SECONDS_ACTIVE
                    if active_count > 0
                    else POLL_SECONDS_EMPTY
                )

                next_scan += interval

                delay = max(
                    0,
                    next_scan - time.monotonic()
                )

                if delay == 0:
                    next_scan = time.monotonic()

                await asyncio.sleep(delay)

    finally:
        db.close()
        running = False
        log("Motore paper trading fermato.")


@app.get("/")
async def root():
    return {
        "service": "SOLANA AUTO BOT PRO",
        "mode": "PAPER_TRADING"
    }


@app.get("/api/status")
async def status():
    db = db_conn()

    try:
        cash, equity, profit, roi, positions = (
            get_snapshot(db)
        )

        return {
            "running": running,
            "mode": "PAPER_TRADING",
            "cash": round(cash, 4),
            "equity": round(equity, 4),
            "profit": round(profit, 4),
            "roi": round(roi, 2),
            "positions": positions,
            "events": recent_events(db),
            "logs": logs[-40:],
            "last_error": last_error,
            "scan": last_scan,
            "wallet_connected": False,
            "limits": {
                "max_positions": MAX_POSITIONS,
                "position_usd": POSITION_USD,
                "stop_loss_pct": STOP_LOSS * 100,
                "take_profit_pct": TAKE_PROFIT * 100,
                "min_liquidity_usd": MIN_LIQUIDITY_USD,
                "min_volume_1h_usd": MIN_VOLUME_1H_USD,
                "min_volume_5m_usd": MIN_VOLUME_5M_USD,
                "poll_seconds_empty": POLL_SECONDS_EMPTY,
                "poll_seconds_active": POLL_SECONDS_ACTIVE
            }
        }

    finally:
        db.close()


@app.post("/api/start")
async def start():
    global running, worker

    if running:
        return {
            "ok": True,
            "running": True
        }

    running = True
    worker = asyncio.create_task(trading_loop())

    return {
        "ok": True,
        "running": True,
        "mode": "PAPER_TRADING"
    }


@app.post("/api/stop")
async def stop():
    global running

    running = False
    log("Arresto richiesto dalla dashboard.")

    return {
        "ok": True,
        "running": False
    }
