"""Fetch and cache market data for all symbols in transaction CSVs."""

from __future__ import annotations

import argparse

from src.config import DATA_DIR, HK_US_PAIRS
from src.holdings import get_equity_holdings
from src.market_data import fetch_eps_history, fetch_ohlcv, fetch_quarterly_eps, latest_prices
from src.pe import build_ttm_pe_series
from src.transactions import load_equity_transactions


def refresh(start: str = "2021-01-01") -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    eq = load_equity_transactions()
    tickers = sorted(eq["symbol"].unique()) if not eq.empty else []
    for us in HK_US_PAIRS.values():
        if us not in tickers:
            tickers.append(us)

    print(f"Refreshing {len(tickers)} tickers...")
    for t in tickers:
        print(f"  {t}")
        fetch_ohlcv(t, start=start)
        fetch_eps_history(t, force=True)
        fetch_quarterly_eps(t)
        build_ttm_pe_series(t, start=start)

    holdings = get_equity_holdings()
    if not holdings.empty:
        prices = latest_prices(holdings["symbol"].tolist())
        print("\nCurrent equity holdings:")
        for _, row in holdings.iterrows():
            p = prices.get(row["symbol"], float("nan"))
            print(f"  {row['symbol']:10s} {row['name']:20s} qty={row['qty']:>8.0f}  price={p}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", default="2021-01-01")
    args = parser.parse_args()
    refresh(start=args.start)
