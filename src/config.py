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
    "\u725b\u8b49",
    "\u718a\u8b49",
    "\u7a9d\u8f2a",
    "\u8a8d\u80a1",
    "\u8a8d\u6cbd",
    "\u8a8d\u8cfc",
)

CSV_HEADER_MAP: dict[str, str] = {
    "\u65e5\u671f": "date",
    "\u8b49\u5238\u5546": "broker",
    "\u4ee3\u865f": "symbol_raw",
    "\u80a1\u7968": "name",
    "\u6210\u4ea4\u50f9\u683c": "price",
    "\u5f35\u6578": "qty",
    "\u624b\u7e8c\u8cbb": "fee",
    "\u7576\u524d\u80a1\u50f9": "current_price",
    "\u6f32\u8dcc": "change_pct",
    "Balance": "balance",
    "\u6301\u5009\u6c34\u4f4d": "position_qty",
    "Note": "note",
    "\u5fc3\u614b": "mindset",
}

REQUIRED_CSV_COLUMNS = ("date", "broker", "symbol_raw", "name", "price", "qty", "fee")
