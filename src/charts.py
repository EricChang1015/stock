from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from src.pe import build_ttm_pe_series, quarterly_fundamentals


def _trade_markers(trades: pd.DataFrame) -> tuple[list, list]:
    buys = trades[trades["qty"] > 0]
    sells = trades[trades["qty"] < 0]
    buy_trace = go.Scatter(
        x=buys["date"],
        y=buys["price"],
        mode="markers",
        name="買入",
        marker=dict(symbol="triangle-up", size=10, color="#26a69a"),
        hovertemplate="買 %{y:.2f}<br>%{x|%Y-%m-%d}<extra></extra>",
    )
    sell_trace = go.Scatter(
        x=sells["date"],
        y=sells["price"].abs(),
        mode="markers",
        name="賣出",
        marker=dict(symbol="triangle-down", size=10, color="#ef5350"),
        hovertemplate="賣 %{y:.2f}<br>%{x|%Y-%m-%d}<extra></extra>",
    )
    return buy_trace, sell_trace


def make_stock_chart(
    ticker: str,
    name: str,
    trades: pd.DataFrame,
    start: str = "2021-01-01",
) -> go.Figure:
    pe_df = build_ttm_pe_series(ticker, start=start)
    fund = quarterly_fundamentals(ticker)

    fig = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=[0.55, 0.25, 0.2],
        subplot_titles=(f"{name} ({ticker}) 日K", "Trailing PE (TTM)", "季度 EPS"),
    )

    if pe_df.empty:
        fig.add_annotation(text="無法取得股價資料", xref="paper", yref="paper", x=0.5, y=0.5)
        return fig

    from src.market_data import fetch_ohlcv

    ohlcv = fetch_ohlcv(ticker, start=start)
    if not ohlcv.empty:
        fig.add_trace(
            go.Candlestick(
                x=ohlcv.index,
                open=ohlcv["Open"],
                high=ohlcv["High"],
                low=ohlcv["Low"],
                close=ohlcv["Close"],
                name="K線",
                increasing_line_color="#26a69a",
                decreasing_line_color="#ef5350",
            ),
            row=1,
            col=1,
        )

    if not trades.empty:
        buy_t, sell_t = _trade_markers(trades)
        fig.add_trace(buy_t, row=1, col=1)
        fig.add_trace(sell_t, row=1, col=1)

    if not fund.empty:
        for _, row in fund.iterrows():
            announce = row.get("earnings_announce") or row["report_date"]
            if pd.notna(announce):
                fig.add_vline(
                    x=announce,
                    line_dash="dot",
                    line_color="rgba(100,100,100,0.5)",
                    row=1,
                    col=1,
                )

    fig.add_trace(
        go.Scatter(
            x=pe_df.index,
            y=pe_df["pe"],
            name="PE (TTM)",
            line=dict(color="#7e57c2", width=1.5),
            customdata=pe_df["ttm_eps"],
            hovertemplate="PE %{y:.1f}<br>TTM EPS %{customdata:.2f}<br>%{x|%Y-%m-%d}<extra></extra>",
        ),
        row=2,
        col=1,
    )

    if not fund.empty:
        colors = ["#26a69a" if v >= 0 else "#ef5350" for v in fund["eps"].fillna(0)]
        fig.add_trace(
            go.Bar(
                x=fund["report_date"],
                y=fund["eps"],
                name="EPS",
                marker_color=colors,
                hovertemplate="EPS %{y:.3f}<br>%{x|%Y-%m-%d}<extra></extra>",
            ),
            row=3,
            col=1,
        )

    avg_cost = None
    if not trades.empty:
        buys = trades[trades["qty"] > 0]
        if not buys.empty:
            avg_cost = (buys["price"] * buys["qty"]).sum() / buys["qty"].sum()
            fig.add_hline(
                y=avg_cost,
                line_dash="dash",
                line_color="#ff9800",
                annotation_text=f"均價 {avg_cost:.2f}",
                row=1,
                col=1,
            )

    fig.update_layout(
        height=820,
        xaxis_rangeslider_visible=False,
        template="plotly_white",
        legend=dict(orientation="h", yanchor="bottom", y=1.02),
        margin=dict(l=50, r=30, t=60, b=40),
    )
    fig.update_yaxes(title_text="股價", row=1, col=1)
    fig.update_yaxes(title_text="PE", row=2, col=1)
    fig.update_yaxes(title_text="EPS", row=3, col=1)
    return fig


def make_pe_comparison(tickers: list[str], labels: list[str], start: str = "2021-01-01") -> go.Figure:
    fig = go.Figure()
    for ticker, label in zip(tickers, labels):
        pe_df = build_ttm_pe_series(ticker, start=start)
        if pe_df.empty or pe_df["pe"].dropna().empty:
            continue
        fig.add_trace(
            go.Scatter(
                x=pe_df.index,
                y=pe_df["pe"],
                name=label,
                mode="lines",
                hovertemplate=f"{label} PE %{{y:.1f}}<extra></extra>",
            )
        )
    fig.update_layout(
        title="同業 PE 比較",
        height=450,
        template="plotly_white",
        yaxis_title="Trailing PE",
    )
    return fig


def make_allocation_pie(holdings: pd.DataFrame) -> go.Figure:
    pos = holdings[holdings["market_value"] > 0].copy()
    fig = go.Figure(
        go.Pie(
            labels=pos["name"],
            values=pos["market_value"],
            hole=0.35,
            textinfo="label+percent",
        )
    )
    fig.update_layout(title="持倉市值分布", height=400, template="plotly_white")
    return fig
