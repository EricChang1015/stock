# -*- coding: utf-8 -*-
from __future__ import annotations

from pathlib import Path

import pandas as pd

from src.config import HK_CSV, US_CSV
from src.symbols import is_warrant, normalize_symbol

CSV_COLUMNS = ["date", "broker", "symbol_raw", "name", "price", "qty", "fee"]


def _read_csv(path: Path) -> pd.DataFrame:
    for enc in ("utf-8-sig", "cp950", "big5"):
        try:
            return pd.read_csv(path, encoding=enc, header=0, names=CSV_COLUMNS)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, encoding="latin-1", header=0, names=CSV_COLUMNS)


def _load_csv(path: Path, market: str) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    df = _read_csv(path)
    df["date"] = pd.to_datetime(df["date"], format="mixed")
    df["symbol_raw"] = df["symbol_raw"].astype(str)
    df["price"] = pd.to_numeric(df["price"], errors="coerce")
    df["qty"] = pd.to_numeric(df["qty"], errors="coerce")
    df["fee"] = pd.to_numeric(df["fee"], errors="coerce").fillna(0)
    df["symbol"] = df["symbol_raw"].map(normalize_symbol)
    df["market"] = market
    df["is_warrant"] = [
        is_warrant(s, n, p)
        for s, n, p in zip(df["symbol_raw"], df["name"], df["price"])
    ]
    df["side"] = df["qty"].apply(lambda q: "buy" if q > 0 else "sell")
    df["amount"] = df["price"] * df["qty"].abs()
    return df[
        [
            "date",
            "broker",
            "symbol",
            "symbol_raw",
            "name",
            "price",
            "qty",
            "fee",
            "side",
            "amount",
            "market",
            "is_warrant",
        ]
    ].sort_values("date")


def load_all_transactions() -> pd.DataFrame:
    frames = [
        _load_csv(HK_CSV, "HK"),
        _load_csv(US_CSV, "US"),
    ]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame()
    return pd.concat(frames, ignore_index=True).sort_values("date")


def load_equity_transactions() -> pd.DataFrame:
    df = load_all_transactions()
    if df.empty:
        return df
    return df[~df["is_warrant"]].copy()
