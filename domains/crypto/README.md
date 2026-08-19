# Crypto Autoresearch

A self-contained autoresearch loop for crypto trading strategies. It is **backtest-only** — no exchange APIs, no wallets, no live trades.

## What it does

1. Downloads daily price data from CoinGecko.
2. Runs the `generate_signals(df)` function in `strategy.py`.
3. Simulates a simple long/cash portfolio with trading costs.
4. Reports `sharpe_ratio`, `total_return`, `max_drawdown`, `num_trades`, and `win_rate`.
5. An LLM agent can propose new `strategy.py` files, run the backtest, and keep only the changes that improve Sharpe.

## Quick start (no LLM)

Run the baseline backtest:

```bash
cd domains/crypto
python evaluate.py
```

You should see output like:

```text
---
sharpe_ratio: 0.850000
total_return: 0.230000
max_drawdown: -0.180000
num_trades: 14
win_rate: 0.570000
final_equity: 1.230000
```

## Run the autonomous loop

Set your LLM API key and model, then create a feature branch:

```bash
cd domains/crypto
git checkout -b autoresearch/crypto-$(date +%b%d)

export LLM_API_KEY="sk-..."
export LLM_PROVIDER="openai"   # or "anthropic"
export MODEL_NAME="gpt-4"       # or "claude-3-7-sonnet-20250219"

python agent_loop.py
```

The loop will:
- commit the current `strategy.py` as a baseline,
- ask the LLM for a better strategy,
- run `evaluate.py`,
- keep the commit if Sharpe improved, otherwise revert,
- repeat up to `MAX_ITERS` times.

## Try a different coin or longer history

```bash
export COIN_ID="dogecoin"   # or "ethereum", "solana", "shiba-inu", etc.
export DAYS="365"
python evaluate.py
```

See `program.md` for the full instructions given to the agent.

## Safety notes

- This is a research and backtesting tool. It is not financial advice.
- It does not place real trades, and it does not store exchange credentials.
- Any strategy that looks good on historical data can still lose money in live markets.
- Memecoins are especially volatile and illiquid. Always paper-trade before risking capital.

## How this fits with Akash

This CPU-only backtest can run locally or inside an Akash container. To deploy on Akash:

1. Replace the GPU request in the root `deploy.yaml` with a CPU-only profile.
2. Change the entrypoint to run `python /app/autoresearch/domains/crypto/agent_loop.py`.
3. Pass `LLM_API_KEY`, `LLM_PROVIDER`, and `MODEL_NAME` as environment variables.
4. Mount `/data` as persistent storage so `results.tsv` and cached prices survive restarts.

For fast iteration, run it in Devin or on your laptop first. Akash is useful once you want the agent looping overnight unattended.
