# 港股 / 美股投資分析

從 `hkStockTransactions.csv` 讀取交易紀錄，提供持倉、K 線 + PE、投資篩選儀表板。

## 快速開始

**一鍵啟動（Git Bash / MinGW64）：**

```bash
cd /e/test/stock
bash run.sh              # 安裝依賴 + 更新資料 + 開啟儀表板
bash run.sh --skip-refresh   # 跳過資料更新，直接開儀表板
```

瀏覽器開啟：**http://localhost:8501**

停止儀表板：

```bash
# 正常：在 run.sh 視窗按 Ctrl+C（會一併結束 Streamlit 子程序）
# 若 Git Bash 只關掉 shell、程序仍在背景跑：
bash stop.sh
```

---

**請使用專案內虛擬環境 `.venv`，不要直接 `pip install` 到系統 Python。**

在 Windows 上若對 `C:\Python312\Scripts\` 寫入失敗（`WinError 2` / `.deleteme`），通常是權限不足或該 Python 正被其他程式占用。

### Git Bash / MinGW64

```bash
cd /e/test/stock

# 第一次：建立虛擬環境並安裝依賴
python -m venv .venv
source .venv/Scripts/activate
python -m pip install --upgrade pip
pip install -r requirements.txt

# 之後每次使用
source .venv/Scripts/activate
python refresh.py          # 下載並快取股價 / 財報
streamlit run app.py       # 開啟儀表板 → http://localhost:8501
```

不啟用 activate 也可以（路徑寫法給 Git Bash）：

```bash
.venv/Scripts/python -m pip install -r requirements.txt
.venv/Scripts/python refresh.py
.venv/Scripts/streamlit run app.py
```

### PowerShell

```powershell
cd e:\test\stock
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python refresh.py
streamlit run app.py
```

### 常見錯誤

| 錯誤 | 原因 | 解法 |
|------|------|------|
| `WinError 2` / `.deleteme` | 裝到系統 Python 失敗 | 改用上方 `.venv` 流程 |
| `No module named 'pandas'` | 依賴沒裝成功 | 確認 `source .venv/Scripts/activate` 後再 `pip install` |
| `streamlit: command not found` | 未在 venv 內，或未安裝 | 用 `streamlit run app.py`（activate 後）或 `.venv/Scripts/streamlit run app.py` |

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
