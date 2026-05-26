from __future__ import annotations

from datetime import datetime

import pandas as pd
import yfinance as yf

from src.config import DATA_DIR


def _cache_path(ticker: str, kind: str) -> str:
    safe = ticker.replace(".", "_")
    return str(DATA_DIR / f"{safe}_{kind}.parquet")


def fetch_ohlcv(ticker: str, start: str = "2021-01-01") -> pd.DataFrame:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cache = _cache_path(ticker, "ohlcv")
    try:
        cached = pd.read_parquet(cache)
        cached.index = pd.to_datetime(cached.index)
        if not cached.empty and cached.index.max().date() >= (
            datetime.now().date() - pd.Timedelta(days=3)
        ):
            return cached
    except Exception:
        cached = pd.DataFrame()

    obj = yf.Ticker(ticker)
    hist = obj.history(start=start, auto_adjust=True)
    if hist.empty:
        return cached if not cached.empty else hist

    hist.index = pd.to_datetime(hist.index.tz_localize(None))
    hist = hist[["Open", "High", "Low", "Close", "Volume"]]
    hist.to_parquet(cache)
    return hist


def fetch_quarterly_eps(ticker: str) -> pd.DataFrame:
    """Return quarterly diluted EPS with report dates."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cache = _cache_path(ticker, "eps")
    try:
        return pd.read_parquet(cache)
    except Exception:
        pass

    obj = yf.Ticker(ticker)
    qis = obj.quarterly_income_stmt
    if qis is None or qis.empty:
        return pd.DataFrame(columns=["report_date", "eps"])

    eps_row = None
    for label in ("Diluted EPS", "Basic EPS"):
        if label in qis.index:
            eps_row = qis.loc[label]
            break
    if eps_row is None:
        return pd.DataFrame(columns=["report_date", "eps"])

    rows = []
    for dt, val in eps_row.items():
        if pd.isna(val):
            continue
        rows.append({"report_date": pd.Timestamp(dt), "eps": float(val)})

    df = pd.DataFrame(rows).sort_values("report_date")
    if not df.empty:
        df.to_parquet(cache)
    return df


def fetch_earnings_dates(ticker: str) -> pd.Series:
    obj = yf.Ticker(ticker)
    try:
        ed = obj.get_earnings_dates(limit=40)
        if ed is not None and not ed.empty:
            return pd.to_datetime(ed.index.tz_localize(None))
    except Exception:
        pass
    return pd.Series(dtype="datetime64[ns]")


def fetch_info(ticker: str) -> dict:
    obj = yf.Ticker(ticker)
    return obj.info or {}


def latest_prices(tickers: list[str]) -> dict[str, float]:
    if not tickers:
        return {}
    obj = yf.Tickers(" ".join(tickers))
    prices: dict[str, float] = {}
    for t in tickers:
        try:
            prices[t] = float(obj.tickers[t].fast_info["last_price"])
        except Exception:
            try:
                hist = obj.tickers[t].history(period="5d")
                if not hist.empty:
                    prices[t] = float(hist["Close"].iloc[-1])
            except Exception:
                prices[t] = float("nan")
    return prices
