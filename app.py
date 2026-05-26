"""港股 / 美股投資分析儀表板"""

from __future__ import annotations

import streamlit as st
import pandas as pd

from src.charts import make_allocation_pie, make_pe_comparison, make_stock_chart
from src.config import HK_CSV, HK_US_PAIRS, US_CSV
from src.holdings import enrich_with_prices, get_equity_holdings
from src.market_data import latest_prices
from src.screening import cross_market_pairs, screen_stocks
from src.transactions import load_equity_transactions

st.set_page_config(page_title="Stock Dashboard", layout="wide", page_icon="📈")

st.title("📈 港股 / 美股投資分析")
st.caption("資料來源：hkStockTransactions.csv · yfinance · 新增交易後按「重新載入資料」")


@st.cache_data(ttl=3600, show_spinner="載入市場資料...")
def cached_prices(tickers: tuple[str, ...]) -> dict[str, float]:
    return latest_prices(list(tickers))


@st.cache_data(ttl=3600, show_spinner="執行篩選分析...")
def cached_screen(tickers: tuple[str, ...], names: dict[str, str]) -> pd.DataFrame:
    return screen_stocks(list(tickers), names)


def main() -> None:
    if st.sidebar.button("🔄 重新載入資料"):
        st.cache_data.clear()
        st.rerun()

    page = st.sidebar.radio(
        "頁面",
        ["持倉總覽", "個股深度分析", "投資篩選", "跨市場比較"],
    )

    eq_tx = load_equity_transactions()

    if eq_tx.empty:
        st.warning(f"找不到正股交易紀錄。請確認 {HK_CSV.name} 存在。")
        return

    # ── 持倉總覽 ──
    if page == "持倉總覽":
        holdings = get_equity_holdings()
        if holdings.empty:
            st.info("目前無正股持倉。")
        else:
            tickers = tuple(holdings["symbol"].tolist())
            prices = cached_prices(tickers)
            enriched = enrich_with_prices(holdings, prices)
            display = enriched[
                [
                    "symbol",
                    "name",
                    "qty",
                    "avg_cost",
                    "current_price",
                    "market_value",
                    "pnl",
                    "pnl_pct",
                    "trade_count",
                    "last_trade",
                ]
            ].copy()
            display.columns = [
                "代號",
                "名稱",
                "股數",
                "均價",
                "現價",
                "市值",
                "損益",
                "損益%",
                "交易次數",
                "最後交易",
            ]
            st.dataframe(
                display.style.format(
                    {
                        "均價": "{:.2f}",
                        "現價": "{:.2f}",
                        "市值": "{:,.0f}",
                        "損益": "{:,.0f}",
                        "損益%": "{:.1f}%",
                    },
                    na_rep="—",
                ),
                use_container_width=True,
                hide_index=True,
            )
            total_mv = enriched["market_value"].sum()
            total_pnl = enriched["pnl"].sum()
            c1, c2, c3 = st.columns(3)
            c1.metric("總市值 (HKD)", f"{total_mv:,.0f}")
            c2.metric("總浮動損益", f"{total_pnl:,.0f}")
            c3.metric("持倉標的數", len(enriched))
            if total_mv > 0:
                st.plotly_chart(make_allocation_pie(enriched), use_container_width=True)

    # ── 個股深度分析 ──
    elif page == "個股深度分析":
        if eq_tx.empty:
            st.info("無正股交易紀錄。")
            return

        symbols = eq_tx.groupby(["symbol", "name"]).size().reset_index()[["symbol", "name"]]
        options = [
            f"{row['name']} ({row['symbol']})" for _, row in symbols.iterrows()
        ]
        sym_map = {
            f"{row['name']} ({row['symbol']})": row["symbol"]
            for _, row in symbols.iterrows()
        }
        selected = st.selectbox("選擇標的", options, index=0)
        ticker = sym_map[selected]
        name = selected.split(" (")[0]

        start = st.date_input("起始日期", value=pd.Timestamp("2021-01-01"))
        trades = eq_tx[eq_tx["symbol"] == ticker]

        fig = make_stock_chart(ticker, name, trades, start=str(start))
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("交易紀錄")
        show_trades = trades[
            ["date", "broker", "side", "price", "qty", "fee", "amount"]
        ].sort_values("date", ascending=False)
        show_trades.columns = ["日期", "券商", "方向", "價格", "股數", "手續費", "金額"]
        st.dataframe(show_trades, use_container_width=True, hide_index=True)

        # Peer comparison
        peers = [s for s in symbols["symbol"].tolist() if s != ticker][:4]
        if peers:
            peer_labels = [
                symbols[symbols["symbol"] == s]["name"].iloc[0] for s in peers
            ]
            st.subheader("同業 PE 比較")
            st.plotly_chart(
                make_pe_comparison([ticker] + peers, [name] + peer_labels, start=str(start)),
                use_container_width=True,
            )

    # ── 投資篩選 ──
    elif page == "投資篩選":
        st.markdown(
            """
            五維評分：**估值 25% · 成長 25% · 財務 20% · 動能 15% · 基準 15%**

            🟢 值得關注 · 🟡 持有觀察 · 🟠 謹慎 · 🔴 減碼/回避
            """
        )

        # Default watchlist from holdings + major HK tech
        holdings = get_equity_holdings()
        default_tickers = set(holdings["symbol"].tolist()) if not holdings.empty else set()
        default_tickers.update(
            ["0700.HK", "9988.HK", "9888.HK", "1810.HK", "3690.HK", "1024.HK", "0981.HK"]
        )
        default_tickers.update(HK_US_PAIRS.values())

        names: dict[str, str] = {}
        if not holdings.empty:
            for _, r in holdings.iterrows():
                names[r["symbol"]] = r["name"]

        extra = st.text_input(
            "額外標的 (逗號分隔, 如 AAPL,0700.HK)",
            value="",
        )
        if extra.strip():
            for t in extra.split(","):
                t = t.strip().upper()
                if t and not t.endswith(".HK") and t.isdigit():
                    t = f"{t.zfill(4)}.HK"
                default_tickers.add(t)

        tickers = tuple(sorted(default_tickers))
        with st.spinner("分析中..."):
            result = cached_screen(tickers, names)

        st.dataframe(
            result.sort_values("total_score", ascending=False),
            use_container_width=True,
            hide_index=True,
        )

        green = result[result["recommendation"].str.contains("值得")]
        red = result[result["recommendation"].str.contains("減碼|謹慎")]
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("🟢 值得關注")
            st.dataframe(green[["symbol", "name", "total_score", "pe_ttm", "recommendation"]], hide_index=True)
        with c2:
            st.subheader("🔴 謹慎 / 減碼")
            st.dataframe(red[["symbol", "name", "total_score", "pe_ttm", "recommendation"]], hide_index=True)

    # ── 跨市場比較 ──
    elif page == "跨市場比較":
        st.subheader("港股 vs 美股 ADR 估值")
        pairs = cross_market_pairs()
        st.dataframe(pairs, use_container_width=True, hide_index=True)

        if not pairs.empty:
            import plotly.graph_objects as go

            fig = go.Figure()
            for _, row in pairs.iterrows():
                if row["hk_pe"] and row["us_pe"]:
                    fig.add_trace(
                        go.Bar(name=row["hk_symbol"], x=["HK PE", "US PE"], y=[row["hk_pe"], row["us_pe"]])
                    )
            fig.update_layout(barmode="group", height=400, template="plotly_white")
            st.plotly_chart(fig, use_container_width=True)

    st.sidebar.markdown("---")
    st.sidebar.markdown(f"**CSV 路徑**  \n`{HK_CSV}`")
    if US_CSV.exists():
        st.sidebar.markdown(f"`{US_CSV}`")
    else:
        st.sidebar.caption("usStockTransactions.csv 尚未建立")


if __name__ == "__main__":
    main()
