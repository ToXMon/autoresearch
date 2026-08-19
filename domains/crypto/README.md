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

## Deploy on Akash

This CPU-only backtest can run locally or on Akash for long, unattended loops. The repo has dedicated crypto deployment files in the project root.

### 1. Build and push the crypto image

You need a published Docker image before Akash can run it. The example uses GitHub Container Registry (`ghcr.io/toxmon/autoresearch-crypto`).

```bash
# From the repo root
docker login ghcr.io -u YOUR_GITHUB_USERNAME -p YOUR_GITHUB_TOKEN
docker build -f Dockerfile.crypto -t ghcr.io/toxmon/autoresearch-crypto:latest .
docker push ghcr.io/toxmon/autoresearch-crypto:latest
```

### 2. Deploy with Akash Console

1. Open [Akash Console](https://console.akash.network/) and connect your wallet.
2. Choose **"Deploy"** → **"Build from SDL"** and paste the contents of `deploy-crypto.yaml`.
3. Replace the `image:` value with your pushed image reference.
4. Fill in `LLM_API_KEY` in the environment-variable form. Never paste a key into the YAML file.
5. Choose a provider and accept a bid.
6. Once a lease is active, the container exposes an HTTP service on port `8080` served by the generic monitor. You can use it to confirm the deployment is healthy and to browse `/data`.

### 3. Monitor the agent

- **Logs**: Akash Console → deployment → logs. Look for `proposed strategy`, `metrics`, `kept`, and `reverted`.
- **Results**: The agent writes `results.tsv` and cached prices to `/data`. You can download them through the Console shell or the monitor service.
- **Port 8080**: Serves `/health`, `/data`, `/output`, and `/logs` from the persistent volume.

### 4. Stop and extract

- Stop the deployment in Akash Console when `MAX_ITERS` is reached or when you are happy with the results.
- Copy `strategy.py` out of the container (Console shell or `docker cp`) before the lease closes, because only `/data` is on persistent storage. If you want the final code to live on `/data` automatically, set `DATA_DIR=/data` and the agent will already write `results.tsv` there.

### Required environment variables

| Variable | Purpose | Example |
|----------|---------|---------|
| `LLM_API_KEY` | Provider API key | `sk-ant-api03-...` or `sk-...` |
| `LLM_PROVIDER` | `anthropic` or `openai` | `anthropic` |
| `MODEL_NAME` | Model to use | `claude-3-7-sonnet-20250219` or `gpt-4` |
| `COIN_ID` | CoinGecko coin id | `bitcoin` |
| `DAYS` | Backtest history length | `180` |
| `MAX_ITERS` | Number of experiments | `100` |
| `FEE` | Trading cost per trade | `0.001` |
| `SLIPPAGE` | Slippage per trade | `0.001` |

For fast iteration, run the harness locally first. Akash is most useful once you want the agent looping overnight or for hundreds of iterations.
