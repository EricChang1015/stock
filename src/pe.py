from __future__ import annotations

import numpy as np
import pandas as pd

from src.market_data import (
    fetch_earnings_dates,
    fetch_eps_history,
    fetch_fx_series,
    fetch_info,
    fetch_ohlcv,
    fetch_quarterly_eps,
)


def _effective_report_dates(eps_history: pd.DataFrame, ticker: str) -> pd.Series:
    """
    Map fiscal period end to when EPS is reasonably available to the market.
    Prefer earnings announcement dates; otherwise period end + 45 days.
    """
    announces = fetch_earnings_dates(ticker)
    effective = []
    for _, row in eps_history.iterrows():
        rd = row["report_date"]
        eff = rd + pd.Timedelta(days=45)
        if not announces.empty:
            window = announces[(announces >= rd) & (announces <= rd + pd.Timedelta(days=120))]
            if not window.empty:
                eff = window.min()
        effective.append(eff)
    return pd.Series(effective, index=eps_history.index)


def _align_fx_to_index(fx: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    if fx.empty:
        return pd.Series(1.0, index=index)
    aligned = fx.reindex(index, method="ffill")
    aligned = aligned.reindex(index).ffill().bfill()
    return aligned.fillna(1.0)


def build_ttm_pe_series(ticker: str, start: str = "2021-01-01") -> pd.DataFrame:
    """
    Build daily trailing PE from historical TTM/annual EPS and daily close.
    EPS is converted to the listing currency when financialCurrency differs.
    """
    ohlcv = fetch_ohlcv(ticker, start=start)
    if ohlcv.empty:
        return pd.DataFrame()

    eps_history = fetch_eps_history(ticker)
    info = fetch_info(ticker)
    price_ccy = info.get("currency") or "HKD"
    fin_ccy = info.get("financialCurrency") or price_ccy

    result = ohlcv[["Close"]].copy()
    result.rename(columns={"Close": "close"}, inplace=True)
    result["ttm_eps"] = np.nan
    result["ttm_eps_ccy"] = fin_ccy
    result["pe"] = np.nan

    if eps_history.empty:
        return result

    eps_history = eps_history.sort_values("report_date").reset_index(drop=True)
    effective_dates = _effective_report_dates(eps_history, ticker)

    fx = fetch_fx_series(fin_ccy, price_ccy, start="2020-01-01")
    fx_aligned = _align_fx_to_index(fx, result.index)

    for i, row in eps_history.iterrows():
        eff = effective_dates.iloc[i]
        mask = result.index >= eff
        if mask.any():
            if not fx.empty:
                result.loc[mask, "ttm_eps"] = row["eps"] * fx_aligned.loc[mask]
            else:
                result.loc[mask, "ttm_eps"] = row["eps"]

    valid = result["ttm_eps"].notna() & (result["ttm_eps"] != 0)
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
            candidates = earnings_dates[
                (earnings_dates >= rd) & (earnings_dates <= rd + pd.Timedelta(days=120))
            ]
            if not candidates.empty:
                eps_q.at[eps_q.index[i], "earnings_announce"] = candidates.min()
    return eps_q
