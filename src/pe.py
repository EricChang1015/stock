from __future__ import annotations

import numpy as np
import pandas as pd

from src.market_data import fetch_earnings_dates, fetch_ohlcv, fetch_quarterly_eps


def build_ttm_pe_series(ticker: str, start: str = "2021-01-01") -> pd.DataFrame:
    """
    Build daily trailing PE from price / TTM EPS.
    TTM EPS updates on each quarterly report date.
    """
    ohlcv = fetch_ohlcv(ticker, start=start)
    eps_q = fetch_quarterly_eps(ticker)
    if ohlcv.empty:
        return pd.DataFrame()

    result = ohlcv[["Close"]].copy()
    result.rename(columns={"Close": "close"}, inplace=True)
    result["ttm_eps"] = np.nan
    result["pe"] = np.nan

    if eps_q.empty:
        return result

    eps_q = eps_q.sort_values("report_date").reset_index(drop=True)
    eps_q["ttm_eps"] = eps_q["eps"].rolling(4, min_periods=4).sum()

    for _, row in eps_q.dropna(subset=["ttm_eps"]).iterrows():
        rd = row["report_date"]
        mask = result.index >= rd
        result.loc[mask, "ttm_eps"] = row["ttm_eps"]

    valid = result["ttm_eps"] != 0
    result.loc[valid, "pe"] = result.loc[valid, "close"] / result.loc[valid, "ttm_eps"]
    result.loc[result["pe"] < 0, "pe"] = np.nan
    result.loc[result["pe"] > 500, "pe"] = np.nan

    return result


def quarterly_fundamentals(ticker: str) -> pd.DataFrame:
    eps_q = fetch_quarterly_eps(ticker)
    if eps_q.empty:
        return eps_q
    eps_q = eps_q.sort_values("report_date").copy()
    eps_q["eps_yoy"] = eps_q["eps"].pct_change(4) * 100
    earnings_dates = fetch_earnings_dates(ticker)
    if not earnings_dates.empty:
        eps_q["earnings_announce"] = pd.NaT
        for i, rd in enumerate(eps_q["report_date"]):
            candidates = earnings_dates[earnings_dates >= rd - pd.Timedelta(days=120)]
            candidates = candidates[candidates <= rd + pd.Timedelta(days=30)]
            if not candidates.empty:
                eps_q.at[eps_q.index[i], "earnings_announce"] = candidates.min()
    return eps_q
