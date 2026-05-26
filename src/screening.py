from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import HK_US_PAIRS
from src.market_data import fetch_info, fetch_ohlcv, latest_prices
from src.pe import build_ttm_pe_series


def _pe_percentile(ticker: str) -> float | None:
    pe_df = build_ttm_pe_series(ticker)
    pe = pe_df["pe"].dropna()
    if len(pe) < 30:
        return None
    current = pe.iloc[-1]
    return float((pe <= current).mean() * 100)


def _score_valuation(pe_pct: float | None, forward_pe: float | None) -> float:
    if pe_pct is not None:
        if pe_pct <= 25:
            return 5.0
        if pe_pct <= 40:
            return 4.0
        if pe_pct <= 60:
            return 3.0
        if pe_pct <= 75:
            return 2.0
        return 1.0
    if forward_pe is not None and forward_pe > 0:
        if forward_pe < 15:
            return 4.0
        if forward_pe < 25:
            return 3.0
        if forward_pe < 40:
            return 2.0
        return 1.0
    return 2.5


def _score_growth(eps_growth: float | None, rev_growth: float | None) -> float:
    g = eps_growth if eps_growth is not None else rev_growth
    if g is None:
        return 2.5
    if g >= 20:
        return 5.0
    if g >= 10:
        return 4.0
    if g >= 0:
        return 3.0
    if g >= -10:
        return 2.0
    return 1.0


def _score_momentum(ticker: str) -> float:
    ohlcv = fetch_ohlcv(ticker)
    if len(ohlcv) < 200:
        return 2.5
    close = ohlcv["Close"]
    ma200 = close.rolling(200).mean().iloc[-1]
    last = close.iloc[-1]
    ret_3m = close.iloc[-1] / close.iloc[-63] - 1 if len(close) >= 63 else 0
    score = 2.5
    if last > ma200:
        score += 1.0
    else:
        score -= 0.5
    if ret_3m > 0.1:
        score += 1.0
    elif ret_3m > 0:
        score += 0.5
    elif ret_3m < -0.15:
        score -= 1.0
    return float(np.clip(score, 1, 5))


def _recommendation(total: float) -> str:
    if total >= 4.0:
        return "🟢 值得關注"
    if total >= 3.2:
        return "🟡 持有觀察"
    if total >= 2.5:
        return "🟠 謹慎"
    return "🔴 減碼/回避"


def screen_stocks(tickers: list[str], names: dict[str, str] | None = None) -> pd.DataFrame:
    names = names or {}
    prices = latest_prices(tickers)
    rows = []

    for ticker in tickers:
        info = fetch_info(ticker)
        pe_pct = _pe_percentile(ticker)
        fwd_pe = info.get("forwardPE")
        eps_growth = info.get("earningsGrowth")
        if eps_growth is not None:
            eps_growth = eps_growth * 100
        rev_growth = info.get("revenueGrowth")
        if rev_growth is not None:
            rev_growth = rev_growth * 100

        debt = info.get("debtToEquity")
        fcf = info.get("freeCashflow")

        val_s = _score_valuation(pe_pct, fwd_pe)
        gro_s = _score_growth(eps_growth, rev_growth)
        mom_s = _score_momentum(ticker)

        fin_s = 3.0
        if debt is not None:
            if debt < 80:
                fin_s += 0.5
            elif debt > 200:
                fin_s -= 1.0
        if fcf is not None and fcf > 0:
            fin_s += 0.5
        fin_s = float(np.clip(fin_s, 1, 5))

        total = val_s * 0.25 + gro_s * 0.25 + fin_s * 0.20 + mom_s * 0.15 + 2.5 * 0.15
        pe_df = build_ttm_pe_series(ticker)
        cur_pe = pe_df["pe"].dropna().iloc[-1] if not pe_df["pe"].dropna().empty else None

        rows.append(
            {
                "symbol": ticker,
                "name": names.get(ticker, info.get("shortName", ticker)),
                "price": prices.get(ticker),
                "pe_ttm": round(cur_pe, 1) if cur_pe else None,
                "pe_pct_5y": round(pe_pct, 0) if pe_pct else None,
                "forward_pe": round(fwd_pe, 1) if fwd_pe else None,
                "eps_growth_pct": round(eps_growth, 1) if eps_growth else None,
                "score_valuation": round(val_s, 1),
                "score_growth": round(gro_s, 1),
                "score_financial": round(fin_s, 1),
                "score_momentum": round(mom_s, 1),
                "total_score": round(total, 2),
                "recommendation": _recommendation(total),
            }
        )

    df = pd.DataFrame(rows).sort_values("total_score", ascending=False)
    return df


def cross_market_pairs() -> pd.DataFrame:
    rows = []
    for hk, us in HK_US_PAIRS.items():
        hk_pe = build_ttm_pe_series(hk)
        us_pe = build_ttm_pe_series(us)
        hk_cur = hk_pe["pe"].dropna().iloc[-1] if not hk_pe["pe"].dropna().empty else None
        us_cur = us_pe["pe"].dropna().iloc[-1] if not us_pe["pe"].dropna().empty else None
        rows.append(
            {
                "hk_symbol": hk,
                "us_symbol": us,
                "hk_pe": round(hk_cur, 1) if hk_cur else None,
                "us_pe": round(us_cur, 1) if us_cur else None,
                "cheaper": hk if (hk_cur and us_cur and hk_cur < us_cur) else us if hk_cur and us_cur else None,
            }
        )
    return pd.DataFrame(rows)
