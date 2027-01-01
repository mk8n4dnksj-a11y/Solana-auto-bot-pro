
"""
SOLANA AUTO BOT PRO — PAPER TRADING API
10 posizioni virtuali, eventi di apertura/chiusura e storico.
Nessuna transazione reale e nessuna chiave privata.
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
MAX_TRACKED_TOKENS = 20

TARGET_PROFIT_USD = 500.0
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
history = []


def now():
    return datetime.now(timezone.utc).isoformat()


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

    # Compatibilità con il database creato dalla versione precedente.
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


def log(message):
    logs.append(f"{now()} {message}")
    del logs[:-100]


async def fetch_pairs():
    url = "https://api.dexscreener.com/latest/dex/search/?q=SOL"

    async with httpx.AsyncClient(timeout=15) as client:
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
            liquidity = float(
                (item.get("liquidity") or {}).get("usd") or 0
            )
            volume = float(
                (item.get("volume") or {}).get("h1") or 0
            )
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
                "price": price
            })

        if len(pairs) >= MAX_TRACKED_TOKENS:
            break

    return pairs


def snapshot(db, price_map=None):
    cash = float(
        db.execute(
            "SELECT cash FROM state WHERE id=1"
        ).fetchone()["cash"]
    )

    rows = db.execute(
        "SELECT * FROM positions ORDER BY opened, token"
    ).fetchall()

    equity = cash
    result = []

    for pos in rows:
        price_data = (price_map or {}).get(pos["token"])
        price = (
            float(price_data["price"])
            if price_data
            else float(pos["entry"])
        )

        value = float(pos["usd"]) * price / float(pos["entry"])
        pnl = value - float(pos["usd"])
        equity += value

        result.append({
            "open": True,
            "token": pos["symbol"],
            "address": pos["token"],
            "entry": round(float(pos["entry"]), 10),
            "amount": round(value, 4),
            "pnl": round(pnl, 4),
            "opened": pos["opened"]
        })

    while len(result) < MAX_POSITIONS:
        result.append({
            "open": False,
            "token": None,
            "address": None,
            "entry": 0,
            "amount": 0,
            "pnl": 0,
            "opened": None
        })

    return cash, equity, result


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
    global running, last_error

    db = db_conn()
    session_start = time.monotonic()

    try:
        log("Paper trading avviato.")

        while running:
            if time.monotonic() - session_start >= SESSION_HOURS * 3600:
                log("Sessione di 12 ore terminata.")
                running = False
                break

            try:
                pairs = await fetch_pairs()
                prices = {p["token"]: p for p in pairs}

                positions = db.execute(
                    "SELECT * FROM positions"
                ).fetchall()

                cash = float(
                    db.execute(
                        "SELECT cash FROM state WHERE id=1"
                    ).fetchone()["cash"]
                )

                # Chiusure simulate: registra la vendita prima di liberare il posto.
                for pos in positions:
                    p = prices.get(pos["token"])
                    if not p:
                        continue

                    change = (
                        p["price"] / float(pos["entry"])
                    ) - 1

                    if change <= -STOP_LOSS or change >= TAKE_PROFIT:
                        pnl = float(pos["usd"]) * change
                        cash += float(pos["usd"]) + pnl

                        db.execute("""
                            INSERT INTO trades
                            (time,symbol,action,price,usd,pnl,token)
                            VALUES(?,?,?,?,?,?,?)
                        """, (
                            now(),
                            pos["symbol"],
                            "SELL_SIMULATED",
                            p["price"],
                            pos["usd"],
                            pnl,
                            pos["token"]
                        ))

                        db.execute(
                            "DELETE FROM positions WHERE token=?",
                            (pos["token"],)
                        )

                        log(
                            f"VENDITA SIMULATA {pos['symbol']} "
                            f"P/L ${pnl:.2f}"
                        )

                db.execute(
                    "UPDATE state SET cash=? WHERE id=1",
                    (cash,)
                )
                db.commit()

                cash, equity, positions_view = snapshot(db, prices)
                profit = equity - START_CASH_USD

                history.append(round(equity, 4))
                del history[:-100]

                if profit >= TARGET_PROFIT_USD:
                    log("Soglia di profitto raggiunta. Bot fermato.")
                    running = False
                    break

                open_rows = db.execute(
                    "SELECT token FROM positions"
                ).fetchall()

                held = {r["token"] for r in open_rows}
                count = len(held)

                # Nuove aperture simulate.
                for p in pairs:
                    if count >= MAX_POSITIONS or cash < POSITION_USD:
                        break

                    if p["token"] in held:
                        continue

                    db.execute("""
                        INSERT INTO positions
                        (token,symbol,entry,usd,opened)
                        VALUES(?,?,?,?,?)
                    """, (
                        p["token"],
                        p["symbol"],
                        p["price"],
                        POSITION_USD,
                        now()
                    ))

                    db.execute("""
                        INSERT INTO trades
                        (time,symbol,action,price,usd,pnl,token)
                        VALUES(?,?,?,?,?,?,?)
                    """, (
                        now(),
                        p["symbol"],
                        "BUY_SIMULATED",
                        p["price"],
                        POSITION_USD,
                        0,
                        p["token"]
                    ))

                    cash -= POSITION_USD
                    count += 1
                    held.add(p["token"])

                    log(
                        f"ACQUISTO SIMULATO {p['symbol']} "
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
                log(f"Errore: {last_error}")

            await asyncio.sleep(POLL_SECONDS)

    finally:
        db.close()
        running = False
        log("Motore fermato.")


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
        # Usa i prezzi più recenti disponibili dalla cronologia del bot.
        cash, equity, positions = snapshot(db)

        profit = equity - START_CASH_USD
        roi = profit / START_CASH_USD * 100

        return {
            "running": running,
            "mode": "PAPER_TRADING",
            "cash": round(cash, 4),
            "equity": round(equity, 4),
            "profit": round(profit, 4),
            "roi": round(roi, 2),
            "positions": positions,
            "history": history,
            "events": recent_events(db),
            "logs": logs[-30:],
            "last_error": last_error,
            "wallet_connected": False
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
    log("Arresto richiesto.")

    return {
        "ok": True,
        "running": False
    }
