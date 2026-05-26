from __future__ import annotations

import pandas as pd

from src.transactions import load_all_transactions, load_equity_transactions


def _compute_holdings(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()

    rows = []
    for (symbol, name, market, is_warrant), grp in df.groupby(
        ["symbol", "name", "market", "is_warrant"], sort=False
    ):
        grp = grp.sort_values("date")
        qty = grp["qty"].sum()
        if qty == 0:
            continue

        position_qty = 0.0
        cost_total = 0.0
        for _, t in grp.iterrows():
            if t["qty"] > 0:
                cost_total += t["price"] * t["qty"]
                position_qty += t["qty"]
            else:
                sell_qty = abs(t["qty"])
                if position_qty > 0:
                    avg = cost_total / position_qty
                    sold = min(sell_qty, position_qty)
                    cost_total -= avg * sold
                    position_qty -= sold
        avg_cost = cost_total / position_qty if position_qty else 0.0
        total_fee = grp["fee"].sum()
        last_trade = grp["date"].max()

        rows.append(
            {
                "symbol": symbol,
                "name": name,
                "market": market,
                "is_warrant": is_warrant,
                "qty": qty,
                "avg_cost": avg_cost,
                "total_fee": total_fee,
                "last_trade": last_trade,
                "trade_count": len(grp),
            }
        )

    return pd.DataFrame(rows).sort_values(["is_warrant", "market", "symbol"])


def get_equity_holdings() -> pd.DataFrame:
    return _compute_holdings(load_equity_transactions())


def get_all_holdings() -> pd.DataFrame:
    return _compute_holdings(load_all_transactions())


def enrich_with_prices(holdings: pd.DataFrame, prices: dict[str, float]) -> pd.DataFrame:
    if holdings.empty:
        return holdings
    out = holdings.copy()
    out["current_price"] = out["symbol"].map(prices)
    out["market_value"] = out["current_price"] * out["qty"]
    out["cost_basis"] = out["avg_cost"] * out["qty"]
    out["pnl"] = out["market_value"] - out["cost_basis"] - out["total_fee"]
    out["pnl_pct"] = (out["pnl"] / out["cost_basis"].replace(0, pd.NA)) * 100
    return out
