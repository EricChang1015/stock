import re

from src.config import WARRANT_KEYWORDS


def normalize_symbol(raw: str) -> str:
    """HKG:0700 / 0700.HK -> 0700.HK"""
    raw = raw.strip().upper()
    if raw.startswith("HKG:"):
        code = raw.split(":", 1)[1]
        return f"{code.zfill(4)}.HK"
    if raw.endswith(".HK"):
        code = raw[:-3]
        return f"{code.zfill(4)}.HK"
    return raw


def is_warrant(symbol: str, name: str | object, price: float) -> bool:
    name_str = str(name or "")
    if any(kw in name_str for kw in WARRANT_KEYWORDS):
        return True
    sym = normalize_symbol(symbol)
    code = sym.replace(".HK", "")
    # 5-digit HK derivative codes (warrants / CBBCs)
    if re.fullmatch(r"\d{5}", code) and price < 2:
        return True
    return False


def yfinance_ticker(symbol: str) -> str:
    return normalize_symbol(symbol)
