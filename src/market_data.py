# -*- coding: utf-8 -*-
from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import requests
import yfinance as yf

from src.config import DATA_DIR

YAHOO_TS_URL = (
    "https://query2.finance.yahoo.com/ws/fundamentals-timeseries/v1/finance/timeseries/{symbol}"
)
YAHOO_HEADERS = {"User-Agent": "Mozilla/5.0"}
EPS_TS_TYPES = (
    "trailingDilutedEPS",
    "trailingBasicEPS",
    "quarterlyDilutedEPS",
    "quarterlyBasicEPS",
    "annualDilutedEPS",
    "annualBasicEPS",
)


def _cache_path(ticker: str, kind: str) -> str:
    safe = ticker.replace(".", "_")
    return str(DATA_DIR / f"{safe}_{kind}.parquet")


def _fetch_yahoo_timeseries(ticker: str, types: tuple[str, ...]) -> dict[str, list[dict]]:
    period1 = int(datetime(2018, 1, 1).timestamp())
    period2 = int(datetime.now().timestamp()) + 86400
    merged: dict[str, list[dict]] = {}
    # Yahoo returns empty trailing series when too many types are requested at once.
    for tp in types:
        url = (
            f"{YAHOO_TS_URL.format(symbol=ticker)}"
            f"?period1={period1}&period2={period2}&type={tp}"
        )
        resp = requests.get(url, headers=YAHOO_HEADERS, timeout=30)
        resp.raise_for_status()
        payload = resp.json().get("timeseries", {}).get("result", [])
        if payload:
            merged[tp] = payload[0].get(tp, [])
    return merged


def _parse_ts_rows(rows: list[dict]) -> pd.DataFrame:
    parsed = []
    for row in rows:
        value = row.get("reportedValue", {}).get("raw")
        if value is None or pd.isna(value):
            continue
        parsed.append(
            {
                "report_date": pd.Timestamp(row["asOfDate"]),
                "eps": float(value),
                "period_type": row.get("periodType", ""),
                "currency": row.get("currencyCode"),
            }
        )
    if not parsed:
        return pd.DataFrame(columns=["report_date", "eps", "period_type", "currency"])
    return pd.DataFrame(parsed).sort_values("report_date").drop_duplicates("report_date")


def _fetch_yfinance_quarterly_eps(ticker: str) -> pd.DataFrame:
    obj = yf.Ticker(ticker)
    qis = obj.quarterly_income_stmt
    if qis is None or qis.empty:
        return pd.DataFrame(columns=["report_date", "eps", "period_type", "currency"])

    eps_row = None
    for label in ("Diluted EPS", "Basic EPS"):
        if label in qis.index:
            eps_row = qis.loc[label]
            break
    if eps_row is None:
        return pd.DataFrame(columns=["report_date", "eps", "period_type", "currency"])

    fin_ccy = (obj.info or {}).get("financialCurrency")
    rows = []
    for dt, val in eps_row.items():
        if pd.isna(val):
            continue
        rows.append(
            {
                "report_date": pd.Timestamp(dt),
                "eps": float(val),
                "period_type": "3M",
                "currency": fin_ccy,
            }
        )
    return pd.DataFrame(rows).sort_values("report_date")


def _compute_ttm_from_quarterly(q_eps: pd.DataFrame) -> pd.DataFrame:
    if q_eps.empty:
        return pd.DataFrame(columns=["report_date", "eps", "period_type", "currency"])
    q = q_eps.sort_values("report_date").copy()
    q["eps"] = q["eps"].rolling(4, min_periods=4).sum()
    q = q.dropna(subset=["eps"])
    q["period_type"] = "TTM"
    return q[["report_date", "eps", "period_type", "currency"]]


def fetch_eps_history(ticker: str, force: bool = False) -> pd.DataFrame:
    """Historical EPS points: trailing TTM preferred, annual backfill for older periods."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    cache = _cache_path(ticker, "eps_history")
    if not force:
        try:
            cached = pd.read_parquet(cache)
            if not cached.empty:
                cached["report_date"] = pd.to_datetime(cached["report_date"])
                age = datetime.now() - cached["fetched_at"].iloc[0].to_pydatetime()
                if age < timedelta(days=1):
                    return cached.drop(columns=["fetched_at"])
        except Exception:
            pass

    ts = _fetch_yahoo_timeseries(ticker, EPS_TS_TYPES)
    trailing = _parse_ts_rows(ts.get("trailingDilutedEPS") or ts.get("trailingBasicEPS") or [])
    trailing["period_type"] = "TTM"
    annual = _parse_ts_rows(ts.get("annualDilutedEPS") or ts.get("annualBasicEPS") or [])
    annual["period_type"] = "12M"
    quarterly = _parse_ts_rows(ts.get("quarterlyDilutedEPS") or ts.get("quarterlyBasicEPS") or [])

    yf_q = _fetch_yfinance_quarterly_eps(ticker)
    if not yf_q.empty:
        quarterly = pd.concat([quarterly, yf_q], ignore_index=True)
        quarterly = quarterly.sort_values("report_date").drop_duplicates("report_date", keep="last")

    if trailing.empty and not quarterly.empty:
        trailing = _compute_ttm_from_quarterly(quarterly)

    fin_ccy = None
    for frame in (trailing, annual, quarterly):
        if not frame.empty and frame["currency"].notna().any():
            fin_ccy = frame["currency"].dropna().iloc[-1]
            break
    if fin_ccy:
        for frame in (trailing, annual, quarterly):
            if not frame.empty:
                frame["currency"] = frame["currency"].fillna(fin_ccy)

    # Annual EPS backfills only before the first trailing TTM observation.
    if not trailing.empty and not annual.empty:
        first_trailing = trailing["report_date"].min()
        annual_backfill = annual[annual["report_date"] < first_trailing].copy()
        trailing_all = trailing.copy()
    elif not trailing.empty:
        annual_backfill = pd.DataFrame(columns=annual.columns)
        trailing_all = trailing.copy()
    else:
        annual_backfill = annual.copy()
        trailing_all = pd.DataFrame(columns=trailing.columns)

    history = pd.concat([annual_backfill, trailing_all], ignore_index=True)
    history = history.sort_values("report_date").drop_duplicates("report_date", keep="last")
    history["source"] = history["period_type"].map({"TTM": "trailing", "12M": "annual", "3M": "quarterly"})

    out = history[["report_date", "eps", "period_type", "currency", "source"]].reset_index(drop=True)
    if not out.empty:
        save = out.copy()
        save["fetched_at"] = pd.Timestamp.now()
        save.to_parquet(cache)
    return out


def fetch_quarterly_eps(ticker: str) -> pd.DataFrame:
    """Quarterly EPS for bar chart (prefer diluted quarterly points)."""
    ts = _fetch_yahoo_timeseries(ticker, ("quarterlyDilutedEPS", "quarterlyBasicEPS"))
    quarterly = _parse_ts_rows(ts.get("quarterlyDilutedEPS") or ts.get("quarterlyBasicEPS") or [])
    if quarterly.empty:
        quarterly = _fetch_yfinance_quarterly_eps(ticker)
    if quarterly.empty:
        return pd.DataFrame(columns=["report_date", "eps"])
    return quarterly[["report_date", "eps"]].sort_values("report_date")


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


def _fx_pair(fin_ccy: str, price_ccy: str) -> str | None:
    if fin_ccy == price_ccy:
        return None
    return f"{fin_ccy}{price_ccy}=X"


def fetch_fx_series(fin_ccy: str, price_ccy: str, start: str = "2020-01-01") -> pd.Series:
    """Daily FX rate to convert EPS currency into price currency (multiply EPS by rate)."""
    pair = _fx_pair(fin_ccy, price_ccy)
    if pair is None:
        return pd.Series(dtype=float)
    cache = _cache_path(pair, "fx")
    try:
        cached = pd.read_parquet(cache)
        cached.index = pd.to_datetime(cached.index)
        if not cached.empty:
            return cached["rate"]
    except Exception:
        pass

    hist = yf.Ticker(pair).history(start=start, auto_adjust=True)
    if hist.empty:
        return pd.Series(dtype=float)
    hist.index = pd.to_datetime(hist.index.tz_localize(None))
    series = hist["Close"].rename("rate")
    series.to_frame().to_parquet(cache)
    return series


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
