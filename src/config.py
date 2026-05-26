# -*- coding: utf-8 -*-
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
HK_CSV = ROOT / "hkStockTransactions.csv"
US_CSV = ROOT / "usStockTransactions.csv"

# HK -> US ADR for cross-market comparison
HK_US_PAIRS: dict[str, str] = {
    "9988.HK": "BABA",
    "9888.HK": "BIDU",
    "3690.HK": "MPNGY",
    "1024.HK": "KUASF",
}

WARRANT_KEYWORDS = (
    "\u725b\u8b49",  # 牛證
    "\u718a\u8b49",  # 熊證
    "\u7a9d\u8f2a",  # 窩輪
    "\u8a8d\u80a1",  # 認股
    "\u8a8d\u6cbd",  # 認沽
    "\u8a8d\u8cfc",  # 認購
)
