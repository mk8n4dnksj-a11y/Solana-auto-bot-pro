
"""
SOLANA AUTO BOT PRO — Paper trading
Simulation only: no wallet, private key or real transactions.
"""

import json
import time
import sqlite3
from datetime import datetime, timezone
from urllib.request import Request, urlopen

DB = "paper_trading.db"

START_CASH_USD = 50.0
POSITION_USD = 5.0
MAX_POSITIONS = 10
MAX_TRACKED_TOKENS = 20

TARGET_PROFIT_USD = 500.0
STOP_LOSS = 0.05
TAKE_PROFIT = 0.10

MIN_LIQUIDITY_USD = 25_000
MIN_VOLUME_1H_USD = 5_000
POLL_SECONDS = 10

SESSION_HOURS = 12
SESSION_SECONDS = SESSION_HOURS * 60 * 60

def connect():
    db = sqlite3.connect(DB)

    db.execute("""
        CREATE TABLE IF NOT EXISTS state (
            id INTEGER PRIMARY KEY CHECK(id=1),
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
            pnl REAL
        )
    """)

    db.execute("""
        CREATE TABLE IF NOT EXISTS session (
            id INTEGER PRIMARY KEY CHECK(id=1),
            starting_equity REAL NOT NULL
        )
    """)

    db.execute(
        "INSERT OR IGNORE INTO state(id,cash) VALUES(1,?)",
        (START_CASH_USD,)
    )

    db.execute(
        "INSERT OR IGNORE INTO session(id,starting_equity) VALUES(1,?)",
        (START_CASH_USD,)
    )

    db.commit()
    return db


def get_json(url):
    req = Request(
        url,
        headers={"User-Agent": "SOLANA-AUTO-BOT-PRO/1.0"}
    )
    with urlopen(req, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def discover_pairs():
    data = get_json(
        "https://api.dexscreener.com/latest/dex/search/?q=SOL"
    )

    pairs = []

    for p in data.get("pairs", []):
        if p.get("chainId") != "solana":
            continue

        liq = (p.get("liquidity") or {}).get("usd") or 0
        vol = (p.get("volume") or {}).get("h1") or 0
        price = float(p.get("priceUsd") or 0)

        token = (p.get("baseToken") or {}).get("address")
        symbol = (p.get("baseToken") or {}).get(
            "symbol", "UNKNOWN"
        )

        if (
            token
            and price > 0
            and liq >= MIN_LIQUIDITY_USD
            and vol >= MIN_VOLUME_1H_USD
        ):
            pairs.append({
                "token": token,
                "symbol": symbol,
                "price": price
            })

    return pairs[:MAX_TRACKED_TOKENS]


def log_trade(db, symbol, action, price, usd, pnl=0.0):
    db.execute(
        """
        INSERT INTO trades(time,symbol,action,price,usd,pnl)
        VALUES(?,?,?,?,?,?)
        """,
        (
            datetime.now(timezone.utc).isoformat(),
            symbol,
            action,
            price,
            usd,
            pnl
        )
    )


def cycle(db):
    pairs = discover_pairs()
    prices = {p["token"]: p for p in pairs}

    cash = db.execute(
        "SELECT cash FROM state WHERE id=1"
    ).fetchone()[0]

    positions = db.execute(
        "SELECT token,symbol,entry,usd FROM positions"
    ).fetchall()

    # Stop loss and take profit
    for token, symbol, entry, usd in positions:
        p = prices.get(token)

        if not p:
            continue

        price = p["price"]
        change = price / entry - 1

        if change <= -STOP_LOSS or change >= TAKE_PROFIT:
            pnl = usd * change
            cash += usd + pnl

            db.execute(
                "DELETE FROM positions WHERE token=?",
                (token,)
            )

            log_trade(
                db, symbol, "SELL_SIMULATED",
                price, usd, pnl
            )

            print(
                f"SELL {symbol}: simulated P/L ${pnl:.2f}"
            )

    db.execute(
        "UPDATE state SET cash=? WHERE id=1",
        (cash,)
    )
    db.commit()

    positions = db.execute(
        "SELECT token,symbol,entry,usd FROM positions"
    ).fetchall()

    # Calculate total virtual equity
    equity = cash
    all_prices_available = True

    for token, symbol, entry, usd in positions:
        p = prices.get(token)

        if not p:
            all_prices_available = False
            continue

        equity += usd * (p["price"] / entry)

    starting_equity = db.execute(
        "SELECT starting_equity FROM session WHERE id=1"
    ).fetchone()[0]

    profit = equity - starting_equity

    print(
        f"Equity: ${equity:.2f} | "
        f"Profit: ${profit:.2f} | "
        f"Positions: {len(positions)}"
    )

    # Automatic session stop at target
    if profit >= TARGET_PROFIT_USD:
        print("PROFIT TARGET REACHED!")

        if not all_prices_available:
            print(
                "Waiting for prices to close every virtual position."
            )
            return False

        for token, symbol, entry, usd in positions:
            price = prices[token]["price"]
            pnl = usd * (price / entry - 1)

            cash += usd + pnl

            log_trade(
                db, symbol, "SELL_TARGET_SIMULATED",
                price, usd, pnl
            )

            db.execute(
                "DELETE FROM positions WHERE token=?",
                (token,)
            )

            print(f"CLOSED {symbol}: P/L ${pnl:.2f}")

        db.execute(
            "UPDATE state SET cash=? WHERE id=1",
            (cash,)
        )
        db.commit()

        print("ALL VIRTUAL POSITIONS CLOSED.")
        print("SESSION AUTOMATICALLY STOPPED.")
        return True

    # No new positions if target reached but prices are missing
    if profit >= TARGET_PROFIT_USD:
        return False

    # Open virtual positions
    open_count = len(positions)
    held = {r[0] for r in positions}

    for p in pairs:
        if open_count >= MAX_POSITIONS or cash < POSITION_USD:
            break

        if p["token"] in held:
            continue

        cash -= POSITION_USD

        db.execute(
            """
            INSERT OR IGNORE INTO positions
            (token,symbol,entry,usd,opened)
            VALUES(?,?,?,?,?)
            """,
            (
                p["token"],
                p["symbol"],
                p["price"],
                POSITION_USD,
                datetime.now(timezone.utc).isoformat()
            )
        )

        log_trade(
            db, p["symbol"], "BUY_SIMULATED",
            p["price"], POSITION_USD
        )

        open_count += 1
        held.add(p["token"])

        print(
            f"BUY {p['symbol']}: simulated ${POSITION_USD:.2f}"
        )

    db.execute(
        "UPDATE state SET cash=? WHERE id=1",
        (cash,)
    )
    db.commit()

    return False


def close_all_positions(db):
    pairs = discover_pairs()
    prices = {p["token"]: p for p in pairs}

    positions = db.execute(
        "SELECT token,symbol,entry,usd FROM positions"
    ).fetchall()

    cash = db.execute(
        "SELECT cash FROM state WHERE id=1"
    ).fetchone()[0]

    for token, symbol, entry, usd in positions:
        p = prices.get(token)

        if not p:
            print(f"Waiting for price: {symbol}")
            continue

        price = p["price"]
        pnl = usd * (price / entry - 1)

        cash += usd + pnl

        log_trade(
            db, symbol, "SELL_SESSION_END_SIMULATED",
            price, usd, pnl
        )

        db.execute(
            "DELETE FROM positions WHERE token=?",
            (token,)
        )

        print(f"SESSION CLOSE {symbol}: ${pnl:.2f}")

    db.execute(
        "UPDATE state SET cash=? WHERE id=1",
        (cash,)
    )
    db.commit()

    remaining = db.execute(
        "SELECT COUNT(*) FROM positions"
    ).fetchone()[0]

    return remaining == 0
    db = connect()

    print("SOLANA AUTO BOT PRO")
    print("PAPER TRADING ONLY")
    print("Target: +$500 virtual profit")

    while True:
        try:
            finished = cycle(db)

            if finished:
                break

        except Exception as exc:
            print("Cycle error:", exc)

        time.sleep(POLL_SECONDS)

    db.close()


if __name__ == "__main__":
    main()
