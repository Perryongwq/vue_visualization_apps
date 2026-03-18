"""
CT600 Dashboard API (Streamlit port).

Reads from backend/data/:
  - data/machines/machines.xlsx
  - data/results/<machine>/*_results*.xlsx
  - data/results/<machine>/*.png
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal

import pandas as pd
from fastapi import APIRouter, HTTPException, Query


router = APIRouter(tags=["ct600"])


DATA_ROOT = Path(__file__).resolve().parents[1] / "data"
RESULTS_DIR = DATA_ROOT / "results"
MACHINES_XLSX = DATA_ROOT / "machines" / "machines.xlsx"


COLORS = {
    "Good": "#2ecc71",
    "No Good": "#e74c3c",
    "Acceptable": "#f39c12",
    "Unknown": "#95a5a6",
}
JUDGMENT_ORDER = ["Good", "No Good", "Acceptable", "Unknown"]


def _clean(value: Any) -> str:
    if not isinstance(value, str):
        value = str(value).strip()
    return re.sub(r'["\'\":;\[\]{}]', "", value).strip()


def _normalize_result_frame(df: pd.DataFrame, folder: str) -> pd.DataFrame:
    # Ported from old_framework/app/data.py
    judgment_col = None
    for col_name in ["AI Judgment", "Judgment", "AI Judgement"]:
        if col_name in df.columns and df[col_name].notna().any():
            judgment_col = col_name
            break

    df = df.copy()
    if judgment_col:
        df["Judgment_Normalized"] = df[judgment_col].fillna("Unknown")
    else:
        df["Judgment_Normalized"] = "Unknown"

    if "Human Judgement" in df.columns:
        df["Human_Judgment"] = df["Human Judgement"].map({"G": "Good", "NG": "No Good"})
    else:
        df["Human_Judgment"] = None

    df["Datetime"] = (
        pd.to_datetime(df["Checked Date and Time"], errors="coerce")
        if "Checked Date and Time" in df.columns
        else pd.NaT
    )

    if "Machine Number" not in df.columns:
        df["Machine Number"] = folder.upper()

    df["Source_Folder"] = folder

    username_col = None
    for col in ["Username", "User", "Checked By", "Inspector", "Operator"]:
        if col in df.columns and df[col].notna().any():
            username_col = col
            break
    df["Username"] = df[username_col].astype(str).str.strip() if username_col else ""

    # Normalize AI judgment string to the known set (best-effort)
    df["Judgment_Normalized"] = (
        df["Judgment_Normalized"].astype(str).str.strip().replace({"nan": "Unknown"})
    )
    df.loc[~df["Judgment_Normalized"].isin(JUDGMENT_ORDER), "Judgment_Normalized"] = (
        "Unknown"
    )

    return df


def _load_all_results() -> pd.DataFrame:
    if not RESULTS_DIR.exists():
        return pd.DataFrame()

    xlsx_files = list(RESULTS_DIR.glob("*/*_results*.xlsx"))
    all_dfs: list[pd.DataFrame] = []
    for path in xlsx_files:
        if path.name.startswith("~$"):
            continue
        try:
            df = pd.read_excel(path)
        except Exception:
            continue
        folder = path.parent.name
        all_dfs.append(_normalize_result_frame(df, folder))

    if not all_dfs:
        return pd.DataFrame()

    combined = pd.concat(all_dfs, ignore_index=True)
    combined = combined.sort_values("Datetime", ascending=True).reset_index(drop=True)
    return combined


def _parse_ymd(s: str | None) -> date | None:
    if not s:
        return None
    return datetime.strptime(s, "%Y-%m-%d").date()


def _filter_df(
    df: pd.DataFrame,
    machines: list[str] | None,
    start: date | None,
    end: date | None,
) -> pd.DataFrame:
    out = df
    if machines:
        out = out[out["Source_Folder"].isin(machines)].copy()
    if start and end and out["Datetime"].notna().any():
        out = out[
            (out["Datetime"].dt.date >= start) & (out["Datetime"].dt.date <= end)
        ].copy()
    return out


def _get_machine_numbers_from_xlsx() -> list[str]:
    if not MACHINES_XLSX.exists():
        return []
    df = pd.read_excel(MACHINES_XLSX, sheet_name=0)
    if df.empty:
        return []
    for name in [
        "Machine Number",
        "Machine",
        "machine number",
        "machine",
        "Machine No",
        "No",
    ]:
        if name in df.columns and df[name].notna().any():
            raw = df[name].dropna().astype(str).str.strip().unique().tolist()
            return sorted(_clean(v) for v in raw if _clean(v))
    col = df.columns[0]
    raw = df[col].dropna().astype(str).str.strip().unique().tolist()
    return sorted(_clean(v) for v in raw if _clean(v))


@router.get("/metadata")
async def metadata() -> dict[str, Any]:
    df = _load_all_results()
    machines_in_results = (
        sorted(df["Source_Folder"].dropna().astype(str).unique().tolist())
        if not df.empty and "Source_Folder" in df.columns
        else []
    )
    machines_from_xlsx = _get_machine_numbers_from_xlsx()

    machines = sorted(set(machines_from_xlsx) | set(machines_in_results))
    min_date = (
        df["Datetime"].min().date().isoformat()
        if not df.empty and df["Datetime"].notna().any()
        else None
    )
    max_date = (
        df["Datetime"].max().date().isoformat()
        if not df.empty and df["Datetime"].notna().any()
        else None
    )
    return {
        "machines": machines,
        "min_date": min_date,
        "max_date": max_date,
        "judgments": JUDGMENT_ORDER,
        "colors": COLORS,
    }


@router.get("/overview")
async def overview(
    machines: list[str] | None = Query(default=None),
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
) -> dict[str, Any]:
    df = _load_all_results()
    if df.empty:
        return {
            "global": {"total": 0, "machines": 0, "good": 0, "good_rate": 0},
            "selected": {"total": 0, "good": 0, "good_rate": 0, "min_y": None, "max_y": None},
            "judgment_counts": {},
            "timeseries": [],
        }

    d_start = _parse_ymd(start)
    d_end = _parse_ymd(end)
    df_filtered = _filter_df(df, machines, d_start, d_end)

    # Global metrics (respect date range but not machine selection, matching old page logic)
    df_global = _filter_df(df, None, d_start, d_end)
    total_all = int(len(df_global))
    machines_all = int(df_global["Source_Folder"].nunique()) if total_all else 0
    good_all = int((df_global["Judgment_Normalized"] == "Good").sum()) if total_all else 0
    good_rate_all = (good_all / total_all * 100.0) if total_all else 0.0

    # Selected metrics (respect both)
    sel_total = int(len(df_filtered))
    sel_good = int((df_filtered["Judgment_Normalized"] == "Good").sum()) if sel_total else 0
    sel_good_rate = (sel_good / sel_total * 100.0) if sel_total else 0.0

    y_col = "Y-Difference (microns)"
    sel_min = float(df_filtered[y_col].min()) if (sel_total and y_col in df_filtered.columns) else None
    sel_max = float(df_filtered[y_col].max()) if (sel_total and y_col in df_filtered.columns) else None

    # Judgment distribution from global (old did global pie)
    judgment_counts = (
        df_global["Judgment_Normalized"].value_counts().reindex(JUDGMENT_ORDER).fillna(0).astype(int).to_dict()
        if total_all
        else {}
    )

    # Timeseries points for scatter (selected)
    ts = []
    if sel_total and "Datetime" in df_filtered.columns and y_col in df_filtered.columns:
        tmp = df_filtered.dropna(subset=["Datetime", y_col]).copy()
        # keep payload small: only required fields
        for _, r in tmp.iterrows():
            ts.append(
                {
                    "datetime": pd.Timestamp(r["Datetime"]).isoformat(),
                    "y_diff": None if pd.isna(r[y_col]) else float(r[y_col]),
                    "judgment": str(r.get("Judgment_Normalized", "Unknown")),
                    "image": str(r.get("Image Name", "")),
                    "machine": str(r.get("Source_Folder", "")),
                }
            )

    return {
        "global": {
            "total": total_all,
            "machines": machines_all,
            "good": good_all,
            "good_rate": good_rate_all,
        },
        "selected": {
            "total": sel_total,
            "good": sel_good,
            "good_rate": sel_good_rate,
            "min_y": sel_min,
            "max_y": sel_max,
        },
        "judgment_counts": judgment_counts,
        "timeseries": ts,
    }


@router.get("/checklist")
async def checklist(
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
) -> dict[str, Any]:
    machines = _get_machine_numbers_from_xlsx()
    if not machines and not MACHINES_XLSX.exists():
        raise HTTPException(
            status_code=400,
            detail="machines.xlsx not found. Place it at backend/data/machines/machines.xlsx",
        )

    df = _load_all_results()
    d_start = _parse_ymd(start)
    d_end = _parse_ymd(end)
    df_filtered = _filter_df(df, None, d_start, d_end)

    y_candidates = ["Y-Difference (microns)", "Y-Difference (Microns)", "Y-Difference"]
    y_col = next((c for c in y_candidates if c in df_filtered.columns), None)

    rows = []
    for machine in machines:
        mask = (
            df_filtered["Source_Folder"].astype(str).str.strip().str.upper()
            == _clean(machine).upper()
        ) if (not df_filtered.empty and "Source_Folder" in df_filtered.columns) else False
        subset = df_filtered.loc[mask].copy() if not df_filtered.empty else pd.DataFrame()
        subset = subset.assign(_dt=pd.to_datetime(subset.get("Datetime"), errors="coerce"))
        subset = subset.dropna(subset=["_dt"]) if "_dt" in subset.columns else subset
        if subset.empty:
            rows.append(
                {
                    "machine": machine,
                    "username": "",
                    "last_inspected": None,
                    "ai_judgment": "",
                    "human_judgment": "",
                    "y_diff": "",
                }
            )
            continue
        latest_row = subset.loc[subset["_dt"].idxmax()]
        ts = pd.Timestamp(latest_row["Datetime"])
        rows.append(
            {
                "machine": machine,
                "username": str(latest_row.get("Username", "")).strip().replace("nan", ""),
                "last_inspected": ts.isoformat(),
                "ai_judgment": str(latest_row.get("Judgment_Normalized", "")).strip().replace("nan", ""),
                "human_judgment": str(latest_row.get("Human_Judgment", "")).strip().replace("nan", ""),
                "y_diff": (
                    "" if not y_col or pd.isna(latest_row.get(y_col)) else str(latest_row.get(y_col)).strip().replace("nan", "")
                ),
            }
        )

    return {"rows": rows}


SortOrder = Literal["asc", "desc"]


@router.get("/machines/{machine}/records")
async def machine_records(
    machine: str,
    start: str | None = Query(default=None),
    end: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=500),
    sort_by: str = Query(default="Datetime"),
    order: SortOrder = Query(default="desc"),
) -> dict[str, Any]:
    df = _load_all_results()
    if df.empty:
        return {"total": 0, "page": page, "page_size": page_size, "rows": []}

    d_start = _parse_ymd(start)
    d_end = _parse_ymd(end)

    df_filtered = _filter_df(df, [machine], d_start, d_end)
    if df_filtered.empty:
        return {"total": 0, "page": page, "page_size": page_size, "rows": []}

    # Sorting
    if sort_by in df_filtered.columns:
        ascending = order == "asc"
        df_filtered = df_filtered.sort_values(sort_by, ascending=ascending)

    total = int(len(df_filtered))
    start_idx = (page - 1) * page_size
    end_idx = min(start_idx + page_size, total)
    page_df = df_filtered.iloc[start_idx:end_idx]

    display_cols = [
        c
        for c in [
            "Image Name",
            "Y-Difference (microns)",
            "Judgment_Normalized",
            "Human_Judgment",
            "Datetime",
            "Username",
        ]
        if c in page_df.columns
    ]
    out_rows = []
    for _, r in page_df[display_cols].iterrows():
        item: dict[str, Any] = {}
        for c in display_cols:
            v = r.get(c)
            if c == "Datetime" and pd.notna(v):
                item[c] = pd.Timestamp(v).isoformat()
            elif isinstance(v, float) and pd.isna(v):
                item[c] = ""
            else:
                item[c] = v if v is not None else ""
        out_rows.append(item)

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "rows": out_rows,
    }


@router.get("/machines/{machine}/images")
async def machine_images(machine: str) -> dict[str, Any]:
    folder = RESULTS_DIR / machine
    if not folder.exists():
        return {"images": []}
    images = sorted([p.name for p in folder.glob("*.png")])
    return {"images": images}

