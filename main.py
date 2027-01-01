
"""
SOLANA AUTO BOT PRO
AUTO REFILL ENGINE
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

# ==========================================
# CONFIGURAZIONE
# ==========================================

DB = "paper_trading.db"

START_CASH_USD = 50.0
POSITION_USD = 2.50
MAX_POSITIONS = 10

POLL_SECONDS_EMPTY = 1
POLL_SECONDS_ACTIVE = 5

MIN_LIQUIDITY_USD = 8000
MIN_VOLUME_1H_USD = 1500
MIN_VOLUME_5M_USD = 150
MIN_TXNS_5M = 4

STOP_LOSS = 0.04
TAKE_PROFIT = 0.025

ESTIMATED_ROUND_TRIP_COST = 0.01
MIN_NET_PROFIT_USD = 0.02

SESSION_HOURS = 12
COOLDOWN_SECONDS = 300
MAX_PRICE_AGE_SECONDS = 90

DEX = "https://api.dexscreener.com"

SEARCH_QUERIES = [
    "SOL",
    "USDC",
    "pump"
]

MAX_DISCOVERY_TOKENS = 30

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
    "updated": None,
    "rejections": {}
}


# ==========================================
# UTILITIES
# ==========================================

def now():
    return datetime.now(timezone.utc).isoformat()


def log(message):
    logs.append(f"{now()} {message}")
    del logs[:-150]


def number(value):
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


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


# ==========================================
# ANALISI TOKEN
# ==========================================

def score_pair(item, diagnostics):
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

    def reject(reason):
        diagnostics[reason] = (
            diagnostics.get(reason, 0) + 1
        )
        return None

    if not token or price <= 0:
        return reject("invalid_price")

    if liquidity < MIN_LIQUIDITY_USD:
        return reject("low_liquidity")

    if vol1h < MIN_VOLUME_1H_USD:
        return reject("low_volume_1h")

    if vol5m < MIN_VOLUME_5M_USD:
        return reject("low_volume_5m")

    if total_txns < MIN_TXNS_5M:
        return reject("low_transactions")

    if change5m < -2 or change5m > 8:
        return reject("bad_price_movement")

    if change1h <= 0 or change1h > 30:
        return reject("bad_hourly_movement")

    if buys <= sells:
        return reject("selling_pressure")

    if vol1h > liquidity * 2:
        return reject("volume_liquidity_anomaly")

    age_ms = number(item.get("pairCreatedAt"))

    if age_ms:
        age_minutes = (
            time.time() * 1000 - age_ms
        ) / 60000

        if age_minutes < 5:
            return reject("too_new")

    buy_ratio = buys / max(sells, 1)

    score = (
        min(change5m, 5) * 1.5
        + min(change1h, 15) * 0.3
        + min(vol1h / max(liquidity, 1), 1.5) * 3
        + min(buy_ratio, 4) * 2
    )

    return {
        "token": token,
        "symbol": symbol,
        "price": price,
        "liquidity": liquidity,
        "volume_1h": vol1h,
        "volume_5m": vol5m,
        "buys": buys,
        "sells": sells,
        "score": score
    }


# ==========================================
# HTTP API
# ==========================================

async def get_json(client, url):
    try:
        response = await client.get(url)

        if response.status_code == 429:
            log("DexScreener: limite richieste raggiunto.")
            return None

        response.raise_for_status()
        return response.json()

    except Exception as exc:
        log("API: " + str(exc)[:150])
        return None


# ==========================================
# PREZZI POSIZIONI APERTE
# ==========================================

async def fetch_open_token_prices(client, tokens):
    unique = list(dict.fromkeys(tokens))

    for start in range(0, len(unique), 30):
        batch = unique[start:start + 30]

        if not batch:
            continue

        url = (
            DEX
            + "/tokens/v1/solana/"
            + ",".join(batch)
        )

        pairs = await get_json(client, url)

        if not isinstance(pairs, list):
            continue

        for item in pairs:
            token_data = item.get("baseToken") or {}

            token = token_data.get("address")
            price = number(item.get("priceUsd"))

            if token not in batch or price <= 0:
                continue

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


# ==========================================
# SCOPERTA MULTI-FONTE
# ==========================================

async def fetch_pairs(client):
    diagnostics = {}

    search_urls = [
        DEX + "/latest/dex/search/?q=" + query
        for query in SEARCH_QUERIES
    ]

    # Ricerca parallela su più termini.
    search_results = await asyncio.gather(
        *[
            get_json(client, url)
            for url in search_urls
        ]
    )

    received_pairs = []

    for data in search_results:
        if isinstance(data, dict):
            received_pairs.extend(
                data.get("pairs") or []
            )

    # Nuovi profili e token in evidenza.
    profile_url = DEX + "/token-profiles/latest/v1"
    boost_url = DEX + "/token-boosts/latest/v1"

    profiles, boosts = await asyncio.gather(
        get_json(client, profile_url),
        get_json(client, boost_url)
    )

    discovery_addresses = set()

    for collection in (profiles, boosts):
        if not isinstance(collection, list):
            continue

        for item in collection:
            if item.get("chainId") != "solana":
                continue

            address = item.get("tokenAddress")

            if address:
                discovery_addresses.add(address)

    addresses = list(discovery_addresses)[
        :MAX_DISCOVERY_TOKENS
    ]

    # Recupera le coppie associate ai nuovi token.
    if addresses:
        token_url = (
            DEX
            + "/tokens/v1/solana/"
            + ",".join(addresses)
        )

        token_pairs = await get_json(
            client, token_url
        )

        if isinstance(token_pairs, list):
            received_pairs.extend(token_pairs)

    # Deduplicazione e selezione delle coppie migliori.
    best_pairs = {}

    for item in received_pairs:
        if item.get("chainId") != "solana":
            continue

        candidate = score_pair(item, diagnostics)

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

        if candidate is None:
            continue

        old_candidate = best_pairs.get(token)

        if (
            old_candidate is None
            or candidate["liquidity"]
            > old_candidate["liquidity"]
        ):
            best_pairs[token] = candidate

    candidates = list(best_pairs.values())

    candidates.sort(
        key=lambda p: p["score"],
        reverse=True
    )

    return candidates, len(received_pairs), diagnostics


# ==========================================
# TRADING
# ==========================================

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

        result.append({
            "open": True,
            "token": row["symbol"],
            "symbol": row["symbol"],
            "address": row["token"],
            "entry": round(entry, 12),
            "price": round(current, 12),
            "usd": round(invested, 4),
            "amount": round(value, 4),
            "pnl": round(value - invested, 4),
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

    roi = (
        profit / START_CASH_USD * 100
        if START_CASH_USD else 0
    )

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


# ==========================================
# MOTORE PRINCIPALE
# ==========================================

async def trading_loop():
    global running, last_error, last_scan

    db = db_conn()

    session_start = time.monotonic()
    scan_number = 0
    next_scan = time.monotonic()

    log("AUTO REFILL ENGINE avviato.")
    log("Ricerca multi-fonte Solana attiva.")
    log("Obiettivo: 10 posizioni simultanee.")

    try:
        async with httpx.AsyncClient(
            timeout=10,
            headers={
                "User-Agent": "SolanaAutoBotPro/2.0"
            },
            limits=httpx.Limits(
                max_connections=20,
                max_keepalive_connections=10
            )
        ) as client:

            while running:

                if (
                    time.monotonic() - session_start
                    >= SESSION_HOURS * 3600
                ):
                    log("Sessione terminata.")
                    running = False
                    break

                try:
                    # 1. Aggiorna i prezzi aperti.
                    open_rows = db.execute(
                        "SELECT token FROM positions"
                    ).fetchall()

                    open_tokens = [
                        row["token"] for row in open_rows
                    ]

                    await fetch_open_token_prices(
                        client, open_tokens
                    )

                    # 2. Cerca nuove opportunità.
                    pairs, received, diagnostics = (
                        await fetch_pairs(client)
                    )

                    scan_number += 1

                    last_scan = {
                        "pairs_received": received,
                        "eligible": len(pairs),
                        "updated": now(),
                        "rejections": diagnostics
                    }

                    cash = float(
                        db.execute(
                            "SELECT cash FROM state WHERE id=1"
                        ).fetchone()["cash"]
                    )

                    # 3. Gestione delle vendite.
                    open_rows = db.execute(
                        "SELECT * FROM positions"
                    ).fetchall()

                    for pos in open_rows:
                        latest = price_cache.get(
                            pos["token"]
                        )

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

                        estimated_net = (
                            float(pos["usd"])
                            * (
                                change
                                - ESTIMATED_ROUND_TRIP_COST
                            )
                        )

                        if change <= -STOP_LOSS:
                            reason = "STOP_LOSS"

                        elif (
                            change >= TAKE_PROFIT
                            and estimated_net
                            >= MIN_NET_PROFIT_USD
                        ):
                            reason = "MICRO_PROFIT"

                        if reason:
                            invested = float(pos["usd"])

                            pnl = (
                                invested
                                * change
                                - invested
                                * ESTIMATED_ROUND_TRIP_COST
                            )

                            returned = max(
                                0,
                                invested + pnl
                            )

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
                                f"{reason} · "
                                f"P/L netto stimato {pnl:+.4f} USD"
                            )

                    db.execute(
                        "UPDATE state SET cash=? WHERE id=1",
                        (cash,)
                    )

                    db.commit()

                    # 4. AUTO REFILL.
                    active_rows = db.execute(
                        "SELECT token FROM positions"
                    ).fetchall()

                    open_tokens = {
                        row["token"] for row in active_rows
                    }

                    free_slots = (
                        MAX_POSITIONS - len(open_tokens)
                    )

                    bought = 0

                    if free_slots > 0:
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

                            # Controlla che il prezzo sia ancora
                            # recente prima dell'acquisto.
                            latest = price_cache.get(token)

                            if latest is None:
                                continue

                            if (
                                time.monotonic()
                                - latest["updated"]
                                > MAX_PRICE_AGE_SECONDS
                            ):
                                continue

                            price = float(latest["price"])

                            if price <= 0:
                                continue

                            cursor = db.execute("""
                                INSERT OR IGNORE INTO positions
                                (token, symbol, entry, usd, opened)
                                VALUES (?, ?, ?, ?, ?)
                            """, (
                                token,
                                pair["symbol"],
                                price,
                                POSITION_USD,
                                now()
                            ))

                            if cursor.rowcount != 1:
                                continue

                            record_trade(
                                db,
                                pair["symbol"],
                                "BUY_SIMULATED",
                                price,
                                POSITION_USD,
                                0,
                                token
                            )

                            cash -= POSITION_USD
                            open_tokens.add(token)
                            bought += 1

                            log(
                                f"AUTO REFILL: "
                                f"{pair['symbol']} "
                                f"${POSITION_USD:.2f} · "
                                f"Score {pair['score']:.2f}"
                            )

                    db.execute(
                        "UPDATE state SET cash=? WHERE id=1",
                        (cash,)
                    )

                    db.commit()

                    # 5. Diagnostica.
                    if scan_number == 1 or scan_number % 5 == 0:
                        log(
                            f"Scansione {scan_number}: "
                            f"{received} coppie, "
                            f"{len(pairs)} candidati, "
                            f"{len(open_tokens)}/{MAX_POSITIONS} "
                            f"posizioni, "
                            f"{bought} nuovi acquisti."
                        )

                        if not pairs:
                            log(
                                "Scarti: "
                                + str(diagnostics)
                            )

                    last_error = None

                except Exception as exc:
                    last_error = str(exc)[:300]

                    log(
                        "ERRORE MOTORE: "
                        + last_error
                    )

                # 6. Frequenza adattiva.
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
        log("AUTO REFILL ENGINE fermato.")


# ==========================================
# API DASHBOARD
# ==========================================

@app.get("/")
async def root():
    return {
        "service": "SOLANA AUTO BOT PRO",
        "mode": "PAPER_TRADING",
        "engine": "AUTO_REFILL"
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
            "engine": "AUTO_REFILL",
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
                "estimated_round_trip_cost_pct":
                    ESTIMATED_ROUND_TRIP_COST * 100,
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

    if worker is not None and not worker.done():
        running = True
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
