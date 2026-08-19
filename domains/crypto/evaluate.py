#!/usr/bin/env python3
"""
Read-only backtest evaluator for crypto strategies.

Fetches historical price data from CoinGecko, runs the strategy defined in
strategy.py, and reports a single set of metrics. The agent may NOT edit this file.
"""

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests

# Ensure strategy.py is found when this script is run from anywhere.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from strategy import generate_signals

DATA_DIR = Path(os.environ.get("DATA_DIR", "data"))
DATA_DIR.mkdir(exist_ok=True)
CACHE_FILE = DATA_DIR / "prices.csv"

COIN_ID = os.environ.get("COIN_ID", "bitcoin")
DAYS = int(os.environ.get("DAYS", "180"))
VS_CURRENCY = os.environ.get("VS_CURRENCY", "usd")
FEE = float(os.environ.get("FEE", "0.001"))  # 0.1% per trade
SLIPPAGE = float(os.environ.get("SLIPPAGE", "0.001"))  # 0.1% slippage per trade


def _is_cache_fresh() -> bool:
    """Return True if the cached price file is less than 1 hour old."""
    if not CACHE_FILE.exists():
        return False
    mtime = CACHE_FILE.stat().st_mtime
    cache_time = pd.Timestamp(mtime, unit="s", tz="UTC")
    return (pd.Timestamp.now(tz="UTC") - cache_time).total_seconds() < 3600


def fetch_data(coin_id: str, days: int, vs_currency: str) -> pd.DataFrame:
    """Download or load cached daily price data from CoinGecko."""
    if _is_cache_fresh():
        return pd.read_csv(CACHE_FILE, index_col="timestamp", parse_dates=["timestamp"])

    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart"
    params = {"vs_currency": vs_currency, "days": days}
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    payload = response.json()

    prices = pd.DataFrame(payload["prices"], columns=["timestamp_ms", "close"])
    volumes = pd.DataFrame(
        payload.get("total_volumes", []), columns=["timestamp_ms", "volume"]
    )

    df = prices.merge(volumes, on="timestamp_ms", how="left")
    df["timestamp"] = pd.to_datetime(df["timestamp_ms"], unit="ms", utc=True)
    df = df.set_index("timestamp").sort_index()
    df = df.drop(columns=["timestamp_ms"])

    # CoinGecko only provides close prices and volume. Approximate OHLC.
    df["open"] = df["close"].shift(1).fillna(df["close"])
    df["high"] = df[["close", "open"]].max(axis=1) * 1.005
    df["low"] = df[["close", "open"]].min(axis=1) * 0.995
    df["volume"] = df["volume"].fillna(1e6)

    # Resample to daily so the Sharpe annualization is consistent.
    df = df.resample("D").agg(
        {
            "open": "first",
            "high": "max",
            "low": "min",
            "close": "last",
            "volume": "sum",
        }
    ).dropna()

    df.to_csv(CACHE_FILE)
    return df


def run_backtest(df: pd.DataFrame, signals: pd.Series, fee: float, slippage: float) -> dict:
    """Run a simple position-based backtest with trading costs."""
    if not signals.index.equals(df.index):
        raise ValueError("signals index must match df index")

    cash = 1.0
    asset = 0.0
    entry_price = 0.0
    equity_curve = []
    trades = []  # completed round trips as (buy_price, sell_price)

    for i in range(len(df)):
        price = df["close"].iloc[i]
        signal = signals.iloc[i]

        if signal == "buy" and cash > 0 and asset == 0:
            asset = cash * (1 - fee - slippage) / price
            cash = 0.0
            entry_price = price
        elif signal == "sell" and asset > 0:
            cash = asset * price * (1 - fee - slippage)
            trades.append((entry_price, price))
            asset = 0.0
            entry_price = 0.0

        equity = cash + asset * price
        equity_curve.append(equity)

    final_equity = equity_curve[-1] if equity_curve else 1.0
    equity = pd.Series(equity_curve, index=df.index)
    returns = equity.pct_change().dropna()

    sharpe = 0.0
    if len(returns) > 1 and returns.std() != 0:
        sharpe = (returns.mean() / returns.std()) * np.sqrt(365)

    running_max = equity.cummax()
    drawdown = (equity - running_max) / running_max
    max_drawdown = drawdown.min()

    wins = 0
    for buy_price, sell_price in trades:
        if sell_price > buy_price:
            wins += 1
    win_rate = wins / len(trades) if trades else 0.0

    total_return = final_equity - 1.0

    return {
        "sharpe_ratio": float(sharpe),
        "total_return": float(total_return),
        "max_drawdown": float(max_drawdown),
        "num_trades": len(trades),
        "win_rate": float(win_rate),
        "final_equity": float(final_equity),
    }


def main():
    df = fetch_data(COIN_ID, DAYS, VS_CURRENCY)
    signals = generate_signals(df)

    valid_values = {"buy", "sell", "hold"}
    if not set(signals.unique()).issubset(valid_values):
        invalid = set(signals.unique()) - valid_values
        raise ValueError(f"strategy returned invalid signal values: {invalid}")

    metrics = run_backtest(df, signals, FEE, SLIPPAGE)

    print("---")
    for key, value in metrics.items():
        if isinstance(value, float):
            print(f"{key}: {value:.6f}")
        else:
            print(f"{key}: {value}")

    return metrics


if __name__ == "__main__":
    main()
