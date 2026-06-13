from __future__ import annotations

from io import BytesIO, StringIO
from pathlib import Path
from urllib.parse import parse_qsl

import pandas as pd


def _read_any_table(source: str, encoding: str | None = None) -> pd.DataFrame:
    if not source:
        raise ValueError("데이터 소스가 비어 있습니다.")

    if source.lower().startswith(("http://", "https://")):
        import requests

        response = requests.get(source, timeout=20)
        response.raise_for_status()
        content_type = response.headers.get("content-type", "").lower()
        body = response.content

        if "excel" in content_type or source.lower().endswith((".xlsx", ".xls")):
            return pd.read_excel(BytesIO(body))
        if "html" in content_type or source.lower().endswith((".html", ".htm")):
            tables = pd.read_html(StringIO(body.decode(encoding or "utf-8", errors="ignore")))
            if not tables:
                raise ValueError("HTML에서 표를 찾지 못했습니다.")
            return tables[0]
        return pd.read_csv(BytesIO(body), encoding=encoding or "utf-8")

    return pd.read_csv(Path(source), encoding=encoding or "utf-8")


def load_fao(source: str) -> pd.DataFrame:
    raw = _read_any_table(source)
    if "Month" not in raw.columns:
        raw = _read_any_table(source, encoding=None)
        if "Month" not in raw.columns:
            raw = pd.read_csv(source, header=1)

    raw.columns = raw.columns.astype(str).str.strip()
    raw["Date"] = pd.to_datetime(raw["Month"], format="%b-%y", errors="coerce")
    return raw.dropna(subset=["Date"])


def load_fao_product(source: str, product: str) -> pd.DataFrame:
    column_map = {
        "flour": "Cereals Price Index",
        "sugar": "Sugar Price Index",
    }
    column = column_map[product]
    df = load_fao(source)
    if column not in df.columns:
        raise ValueError(f"FAO 데이터에 '{column}' 컬럼이 없습니다.")
    return df[["Date", column]].rename(columns={column: "Global"})


def load_korea_local(source: str) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ("cp949", "utf-8-sig", "utf-8"):
        try:
            df = _read_any_table(source, encoding=encoding)
            break
        except Exception as exc:
            last_error = exc
    else:
        raise last_error or ValueError("국내 데이터를 읽지 못했습니다.")

    df.columns = df.columns.astype(str).str.strip()
    if "Date" not in df.columns or "소비자물가지수" not in df.columns:
        raise ValueError("국내 데이터에는 Date, 소비자물가지수 컬럼이 필요합니다.")

    df = df[df["Date"] != "품목"].copy()
    df["Date"] = pd.to_datetime(df["Date"], format="%y-%b", errors="coerce")
    df["Korea"] = pd.to_numeric(df["소비자물가지수"], errors="coerce")
    return df[["Date", "Korea"]].dropna()


def load_kosis(api_key: str, base_url: str, params_text: str) -> pd.DataFrame:
    params = dict(parse_qsl(params_text.lstrip("?"), keep_blank_values=True))
    params.update({"method": "getList", "apiKey": api_key, "format": "json", "jsonVD": "Y"})

    response = requests.get(base_url, params=params, timeout=20)
    response.raise_for_status()
    data = response.json()
    df = pd.DataFrame(data)

    date_col = next((col for col in ["PRD_DE", "PRD_DE_NM", "Date"] if col in df.columns), None)
    value_col = next((col for col in ["DT", "DATA_VALUE", "소비자물가지수"] if col in df.columns), None)
    if date_col is None or value_col is None:
        raise ValueError("KOSIS 응답에서 날짜/값 컬럼을 찾지 못했습니다.")

    df["Date"] = pd.to_datetime(df[date_col].astype(str), format="%Y%m", errors="coerce")
    df["Korea"] = pd.to_numeric(df[value_col], errors="coerce")
    return df[["Date", "Korea"]].dropna().sort_values("Date")
