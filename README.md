# SOLANA AUTO BOT PRO — Balanced (paper trading)

**Simulation only.** This prototype does not connect to a wallet, hold private keys,
sign transactions, or submit real blockchain transactions.

## Run locally
1. Install Python 3.10 or newer.
2. In a terminal, run `python -m pip install -r requirements.txt`.
3. Run `python main.py`.

The script polls DexScreener public data and simulates positions using a small,
fixed-size paper portfolio. It stores simulated state in `paper_trading.db`.

## Important limitations
- This is an educational prototype, not a profitable or production trading system.
- The discovery filter is simplistic and is not a token safety/rug-pull check.
- It does not model fees, slippage, MEV, failed fills, liquidity changes, or execution delays.
- Public market data may be incomplete, delayed, or unavailable.
- Simulation results do not predict live results. You can lose all capital in real crypto trading.
- Do not add wallet seed phrases, private keys, or exchange credentials to this repository.
- GitHub repository upload alone does not run the bot 24/7.
