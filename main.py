
"""
SOLANA AUTO BOT PRO
Paper trading backend — 10 posizioni simultanee.
Nessun wallet, nessuna chiave privata, nessuna transazione reale.
"""

import asyncio
import sqlite3
import time
from datetime import datetime, timezone
from typing import Optional

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

DB = "paper_trading.db"

START_CASH_USD = 50.0
POSITION_USD = 5.0
MAX_POSITIONS = 10

STOP_LOSS = 0.05
TAKE_PROFIT = 0.10

MIN_LIQUIDITY_USD = 25000
MIN_VOLUME_1H_USD = 5000

POLL_SECONDS = 10
SESSION_HOURS = 12

app = FastAPI(title="SOLANA AUTO BOT PRO")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

running = False
worker: Optional[asyncio.Task] = None
last_error = None
logs = []
price_cache = {}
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
        for row in db.execute("PRAGMA table_info(trades)").fetchall()
    }

    if "token" not in columns:
        db.execute("ALTER TABLE trades ADD COLUMN token TEXT")

    db.execute(
        "INSERT OR IGNORE INTO state(id,cash) VALUES(1,?)",
        (START_CASH_USD,)
    )

    db.commit()
    return db


async def fetch_pairs():
    url = "https://api.dexscreener.com/latest/dex/search/?q=SOL"

    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(url)
        response.raise_for_status()
        data = response.json()

    pairs = []
    seen = set()

    for item in data.get("pairs", []):
        if item.get("chainId") != "solana":
            continue

        token_data = item.get("baseToken") or {}
        token = token_data.get("address")
        symbol = token_data.get("symbol", "UNKNOWN")

        try:
            price = float(item.get("priceUsd") or 0)
            liquidity = float((item.get("liquidity") or {}).get("usd") or 0)
            volume = float((item.get("volume") or {}).get("h1") or 0)
        except (TypeError, ValueError):
            continue

        if (
            token
            and token not in seen
            and price > 0
            and liquidity >= MIN_LIQUIDITY_USD
            and volume >= MIN_VOLUME_1H_USD
        ):
            seen.add(token)
            pairs.append({
                "token": token,
                "symbol": symbol,
                "price": price,
                "liquidity": liquidity,
                "volume_1h": volume
            })

        if len(pairs) >= 30:
            break

    return pairs, len(data.get("pairs", []))


def record_trade(db, symbol, action, price, usd, pnl, token):
    db.execute("""
        INSERT INTO trades
        (time, symbol, action, price, usd, pnl, token)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (now(), symbol, action, price, usd, pnl, token))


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
        current_price = (
            float(latest["price"])
            if latest
            else entry
        )

        value = invested * current_price / entry
        pnl = value - invested
        pnl_pct = (current_price / entry - 1) * 100

        result.append({
            "open": True,
            "token": row["symbol"],
            "symbol": row["symbol"],
            "address": row["token"],
            "entry": round(entry, 12),
            "price": round(current_price, 12),
            "usd": round(invested, 4),
            "amount": round(value, 4),
            "pnl": round(pnl, 4),
            "pnl_pct": round(pnl_pct, 3),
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
    equity = cash + sum(p["amount"] for p in positions)
    profit = equity - START_CASH_USD
    roi = (profit / START_CASH_USD) * 100

    return cash, equity, profit, roi, positions


def recent_events(db):
    rows = db.execute("""
        SELECT id, time, symbol, action, price, usd, pnl, token
        FROM trades
        ORDER BY id DESC
        LIMIT 50
    """).fetchall()

    return [
        {
            "id": row["id"],
            "time": row["time"],
            "symbol": row["symbol"],
            "action": row["action"],
            "price": row["price"],
            "usd": row["usd"],
            "pnl": row["pnl"],
            "token": row["token"]
        }
        for row in reversed(rows)
    ]


async def trading_loop():
    global running, last_error, last_scan

    db = db_conn()
    session_start = time.monotonic()
    scan_number = 0

    log("Motore paper trading avviato.")
    log("Ricerca token Solana su DexScreener.")

    try:
        while running:
            if time.monotonic() - session_start >= SESSION_HOURS * 3600:
                log("Sessione di 12 ore terminata. Posizioni conservate.")
                running = False
                break

            try:
                pairs, received = await fetch_pairs()
                scan_number += 1

                last_scan = {
                    "pairs_received": received,
                    "eligible": len(pairs),
                    "updated": now()
                }

                for pair in pairs:
                    price_cache[pair["token"]] = pair

                # Gestione delle posizioni già aperte.
                open_rows = db.execute(
                    "SELECT * FROM positions"
                ).fetchall()

                cash = float(
                    db.execute(
                        "SELECT cash FROM state WHERE id=1"
                    ).fetchone()["cash"]
                )

                for pos in open_rows:
                    pair = price_cache.get(pos["token"])
                    if not pair:
                        continue

                    entry = float(pos["entry"])
                    current = float(pair["price"])
                    change = current / entry - 1

                    if change <= -STOP_LOSS or change >= TAKE_PROFIT:
                        invested = float(pos["usd"])
                        pnl = invested * change
                        cash += invested + pnl

                        record_trade(
                            db,
                            pos["symbol"],
                            "SELL_SIMULATED",
                            current,
                            invested,
                            pnl,
                            pos["token"]
                        )

                        db.execute(
                            "DELETE FROM positions WHERE token=?",
                            (pos["token"],)
                        )

                        log(
                            f"CHIUSURA SIMULATA {pos['symbol']} "
                            f"P/L {pnl:+.2f} USD"
                        )

                db.execute(
                    "UPDATE state SET cash=? WHERE id=1",
                    (cash,)
                )
                db.commit()

                # Controllo obiettivo e nuove aperture.
                cash, equity, profit, roi, active = get_snapshot(db)

                open_tokens = {
                    p["address"] for p in active
                }

                if scan_number == 1 or scan_number % 6 == 0:
                    log(
                        f"Scansione: {received} coppie ricevute, "
                        f"{len(pairs)} superano i filtri, "
                        f"{len(active)}/{MAX_POSITIONS} posizioni aperte."
                    )

                    if not pairs:
                        log(
                            "Nessun token idoneo: il bot attende "
                            "segnali validi."
                        )

                for pair in pairs:
                    if len(open_tokens) >= MAX_POSITIONS:
                        break

                    if cash < POSITION_USD:
                        break

                    token = pair["token"]
                    if token in open_tokens:
                        continue

                    db.execute("""
                        INSERT INTO positions
                        (token, symbol, entry, usd, opened)
                        VALUES (?, ?, ?, ?, ?)
                    """, (
                        token,
                        pair["symbol"],
                        pair["price"],
                        POSITION_USD,
                        now()
                    ))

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
                        f"ACQUISTO SIMULATO {pair['symbol']} "
                        f"${POSITION_USD:.2f}"
                    )

                db.execute(
                    "UPDATE state SET cash=? WHERE id=1",
                    (cash,)
                )
                db.commit()

                last_error = None

            except Exception as exc:
                last_error = str(exc)[:300]
                log(f"ERRORE SCANSIONE: {last_error}")

            await asyncio.sleep(POLL_SECONDS)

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
        cash, equity, profit, roi, positions = get_snapshot(db)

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
                "min_volume_1h_usd": MIN_VOLUME_1H_USD
            }
        }

    finally:
        db.close()


@app.post("/api/start")
async def start():
    global running, worker

    if running:
        return {"ok": True, "running": True}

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
