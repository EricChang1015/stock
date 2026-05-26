# 港股 / 美股投資分析

從 `hkStockTransactions.csv` 讀取交易紀錄，提供持倉、K 線 + PE、投資篩選儀表板。

## 快速開始

```bash
pip install -r requirements.txt
python refresh.py          # 下載並快取股價 / 財報
streamlit run app.py       # 開啟儀表板
```

## 新增交易

1. 在 `hkStockTransactions.csv` 追加一列
2. 儀表板側欄按「重新載入資料」

## 頁面

| 頁面 | 功能 |
|------|------|
| 持倉總覽 | 正股持倉、損益、市值分布 |
| 個股深度分析 | 2021–現在 K 線、Trailing PE、EPS、買賣點 |
| 投資篩選 | 五維評分、值得關注 / 謹慎標的 |
| 跨市場比較 | 港股 vs 美股 ADR PE |

## 資料來源

- 股價 / 財報：yfinance（快取於 `data/`）
- 交易紀錄：本地 CSV

## 美股

建立 `usStockTransactions.csv`（欄位格式與港股相同）即可一併分析。
