# Crypto Autoresearch

This is an autonomous experiment loop for crypto trading strategies. The agent edits `strategy.py`, the evaluator runs a backtest, and the agent keeps only changes that improve the risk-adjusted return.

## Goal

Maximize **Sharpe ratio** over the backtest period, subject to:

- `max_drawdown` should not exceed `-0.30` (30%) unless the improvement is very large.
- `num_trades` should be greater than `0` (the strategy must trade).
- The strategy must run in under 30 seconds and use only the columns provided by `evaluate.py`.
- No live exchange calls, no real trades, no private keys.

## Files

- `README.md` — overview and how to run.
- `strategy.py` — **the only file you edit**. Contains `generate_signals(df)`.
- `evaluate.py` — **read-only**. Downloads price data, runs the backtest, prints metrics.
- `agent_loop.py` — **read-only**. Drives the propose/run/evaluate/keep loop.
- `results.tsv` — experiment log (created at runtime, not committed).

## Data

`evaluate.py` provides a `pandas.DataFrame` with columns:

- `open`
- `high`
- `low`
- `close`
- `volume`

The index is a `datetime` timestamp in UTC.

## Strategy API

`generate_signals(df)` must return a `pandas.Series` of the same length as `df` with one of these values on each row:

- `"buy"` — move to 100% long on the next period.
- `"sell"` — move to 100% cash on the next period.
- `"hold"` — keep the current position.

You may compute any indicators you like from `df` (SMA, EMA, RSI, MACD, Bollinger Bands, volume trends, etc.) using only `numpy` and `pandas`.

## Running one experiment

```bash
python evaluate.py
```

Output looks like:

```text
---
sharpe_ratio: 0.850000
total_return: 0.230000
max_drawdown: -0.180000
num_trades: 14
win_rate: 0.570000
final_equity: 1.230000
```

The key metric is `sharpe_ratio` — higher is better.

## Experiment loop

1. Read `strategy.py`.
2. Propose **one focused change** (for example: add an RSI filter to the SMA crossover, use volume confirmation, tighten the slow SMA window, add a stop-loss rule).
3. Edit `strategy.py` only.
4. `git commit -am "description of the change"`.
5. Run `python evaluate.py`.
6. Parse the output.
7. Append to `results.tsv` with columns:

   ```
   commit  sharpe_ratio  total_return  max_drawdown  num_trades  win_rate  status  description
   ```

   `status` is `keep`, `discard`, or `crash`.
8. If `sharpe_ratio` is strictly higher than the best so far, keep the commit. Otherwise `git reset --hard HEAD~1`.
9. Repeat until `MAX_ITERS` is reached or the human stops you.

## Starting point

The first experiment is always the baseline. Run it before making any edits and log the result.

## Constraints

- Do not install new packages.
- Do not call live exchanges or external APIs from `strategy.py`.
- Do not write files other than `strategy.py` and `results.tsv`.
- Do not modify `evaluate.py`.
- Keep the strategy simple and readable.
