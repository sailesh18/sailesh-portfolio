"""Deterministic technical indicators for the screening layer.

Pure pandas over an ingested daily-candle DataFrame (date-indexed ascending,
columns close + volume - the shape ui/analysis.candles() returns). No network,
no LLM: every number here is reproducible, which is what the screen's score and
the agent's explanations are built on. Short windows degrade gracefully - an
indicator needs its full look-back or it is simply absent.
"""
import pandas as pd


def _round(v, nd=2):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    if f != f:  # NaN
        return None
    return round(f, nd)


def rsi(close: pd.Series, n: int = 14):
    """Classic Wilder RSI on a close series; None until n+1 closes exist."""
    if len(close) < n + 1:
        return None
    delta = close.diff().dropna()
    up = delta.clip(lower=0.0)
    down = -delta.clip(upper=0.0)
    avg_up = up.ewm(alpha=1 / n, adjust=False, min_periods=n).mean().iloc[-1]
    avg_dn = down.ewm(alpha=1 / n, adjust=False, min_periods=n).mean().iloc[-1]
    if avg_dn == 0:
        return 100.0
    return _round(100 - 100 / (1 + avg_up / avg_dn), 1)


def compute(df: pd.DataFrame) -> dict:
    """Indicators for one stock: DMAs, RSI, volume z-score, short momentum."""
    out = {}
    if df is None or df.empty:
        return out
    c = df["close"].astype(float)
    v = df["volume"].astype(float) if "volume" in df else None
    last = float(c.iloc[-1])
    out["close"] = _round(last)
    if len(c) >= 50:
        sma50 = float(c.tail(50).mean())
        out["sma50"] = _round(sma50)
        out["dist_sma50_pct"] = _round((last / sma50 - 1) * 100, 1)
    if len(c) >= 200:
        sma200 = float(c.tail(200).mean())
        out["sma200"] = _round(sma200)
        out["dist_sma200_pct"] = _round((last / sma200 - 1) * 100, 1)
        out["golden"] = bool(c.tail(50).mean() > c.tail(200).mean())
    out["rsi14"] = rsi(c)
    if v is not None and len(v) >= 21:
        v20 = v.iloc[-21:-1]   # baseline excludes today's own volume
        mu, sd = float(v20.mean()), float(v20.std())
        out["volume"] = _round(float(v.iloc[-1]), 0)
        if sd and sd > 0:
            out["volume_z"] = _round((float(v.iloc[-1]) - mu) / sd, 2)
    if len(c) >= 6:
        out["ret_5d_pct"] = _round((last / float(c.iloc[-6]) - 1) * 100, 1)
    if len(c) >= 10:
        prev5, last5 = float(c.iloc[-10:-5].mean()), float(c.iloc[-5:].mean())
        if prev5:
            out["trend_5v5_pct"] = _round((last5 / prev5 - 1) * 100, 1)
    if len(c) >= 21:
        out["low_20d"] = _round(float(c.tail(20).min()))
    return out
