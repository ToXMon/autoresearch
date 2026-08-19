"""
Baseline crypto trading strategy for autoresearch.
Edit only this file.
"""

import pandas as pd


def generate_signals(df: pd.DataFrame) -> pd.Series:
    """
    Return a pandas Series of 'buy', 'sell', 'hold' aligned with df.index.

    df columns: open, high, low, close, volume
    """
    # Simple SMA crossover as a starting point.
    fast = df["close"].rolling(window=10, min_periods=1).mean()
    slow = df["close"].rolling(window=30, min_periods=1).mean()

    signals = pd.Series("hold", index=df.index)
    signals[fast > slow] = "buy"
    signals[fast < slow] = "sell"
    return signals
