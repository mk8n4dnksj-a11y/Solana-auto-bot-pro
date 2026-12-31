"""
SOLANA AUTO BOT PRO — Balanced paper-trading prototype
Simulation only: no wallet, private key, signing, or real transactions.
"""
import json
import time
import sqlite3
from datetime import datetime, timezone
from urllib.request import Request, urlopen

DB = "paper_trading.db"
START_CASH_USD = 50.0
POSITION_USD = 5.0
MAX_POSITIONS = 2
STOP_LOSS = 0.05
TAKE_PROFIT = 0.10
MIN_LIQUIDITY_USD = 25_000
MIN_VOLUME_1H_USD = 5_000
POLL_SECONDS = 90

def connect():
    db = sqlite3.connect(DB)
    db.execute("""CREATE TABLE IF NOT EXISTS state
                  (id INTEGER PRIMARY KEY CHECK(id=1), cash REAL NOT NULL)""")
    db.execute("""CREATE TABLE IF NOT EXISTS positions
                  (token TEXT PRIMARY KEY, symbol TEXT, entry REAL,
                   usd REAL, opened TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS trades
                  (id INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT,
                   symbol TEXT, action TEXT, price REAL, usd REAL, pnl REAL)""")
    db.execute("INSERT OR IGNORE INTO state(id,cash) VALUES(1,?)", (START_CASH_USD,))
    db.commit()
    return db

def get_json(url):
    req = Request(url, headers={"User-Agent": "SOLANA-AUTO-BOT-PRO/1.0"})
    with urlopen(req, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))

def discover_pairs():
    # Public discovery endpoint. This is a simple demo filter, not a safety audit.
    data = get_json("https://api.dexscreener.com/latest/dex/search/?q=SOL")
    pairs = []
    for p in data.get("pairs", []):
        if p.get("chainId") != "solana":
            continue
        liq = (p.get("liquidity") or {}).get("usd") or 0
        vol = (p.get("volume") or {}).get("h1") or 0
        price = float(p.get("priceUsd") or 0)
        token = (p.get("baseToken") or {}).get("address")
        symbol = (p.get("baseToken") or {}).get("symbol", "UNKNOWN")
        if token and price > 0 and liq >= MIN_LIQUIDITY_USD and vol >= MIN_VOLUME_1H_USD:
            pairs.append({"token": token, "symbol": symbol, "price": price,
                          "liquidity": liq, "volume": vol})
    return pairs

def log_trade(db, symbol, action, price, usd, pnl=0.0):
    db.execute("INSERT INTO trades(time,symbol,action,price,usd,pnl) VALUES(?,?,?,?,?,?)",
               (datetime.now(timezone.utc).isoformat(), symbol, action, price, usd, pnl))

def cycle(db):
    pairs = discover_pairs()
    prices = {p["token"]: p for p in pairs}
    cash = db.execute("SELECT cash FROM state WHERE id=1").fetchone()[0]
    positions = db.execute("SELECT token,symbol,entry,usd FROM positions").fetchall()

    # Exit positions on simulated stop-loss / take-profit.
    for token, symbol, entry, usd in positions:
        p = prices.get(token)
        if not p:
            continue
        price = p["price"]
        change = price / entry - 1
        if change <= -STOP_LOSS or change >= TAKE_PROFIT:
            pnl = usd * change
            cash += usd + pnl
            db.execute("DELETE FROM positions WHERE token=?", (token,))
            log_trade(db, symbol, "SELL_SIMULATED", price, usd, pnl)
            print(f"SELL {symbol}: simulated P/L ${pnl:.2f}")

    # Open positions only when the simple discovery filters pass.
    open_count = db.execute("SELECT COUNT(*) FROM positions").fetchone()[0]
    held = {r[0] for r in db.execute("SELECT token FROM positions")}
    for p in pairs:
        if open_count >= MAX_POSITIONS or cash < POSITION_USD:
            break
        if p["token"] in held:
            continue
        # A basic demo entry rule: avoid buying on this cycle; only demonstrate
        # position creation for assets returned by the liquidity/volume filters.
        cash -= POSITION_USD
        db.execute("INSERT OR IGNORE INTO positions(token,symbol,entry,usd,opened) VALUES(?,?,?,?,?)",
                   (p["token"], p["symbol"], p["price"], POSITION_USD,
                    datetime.now(timezone.utc).isoformat()))
        log_trade(db, p["symbol"], "BUY_SIMULATED", p["price"], POSITION_USD, 0)
        open_count += 1
        held.add(p["token"])
        print(f"BUY {p['symbol']}: simulated ${POSITION_USD:.2f}")

    db.execute("UPDATE state SET cash=? WHERE id=1", (cash,))
    db.commit()
    print(f"Cash available: ${cash:.2f} | Open positions: {open_count}")

def main():
    db = connect()
    print("SOLANA AUTO BOT PRO — PAPER TRADING ONLY")
    print("No real trades will be made. Press Ctrl+C to stop.")
    while True:
        try:
            cycle(db)
        except Exception as exc:
            print("Cycle error:", exc)
        time.sleep(POLL_SECONDS)

if __name__ == "__main__":
    main()
