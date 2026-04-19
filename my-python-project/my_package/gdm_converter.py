from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd

MANDATORY_METADATA_FIELDS = {
    "malo",
    "market_area",
    "commodity",
}

UNIT_PATTERN = re.compile(r"(?<![A-Za-z])(mwh|kwh|mw|kw)(?![A-Za-z])", re.IGNORECASE)
TIMESTAMP_HINTS = {"time", "timestamp", "datetime", "date", "von", "bis"}
ENERGY_HINTS = {"load", "energy", "verbrauch", "leistung", "value", "menge"}


@dataclass
class ExtractionResult:
    dataframe: pd.DataFrame
    metadata: dict[str, Any]
    timestamp_column: str
    energy_column: str
    energy_unit: str
    confidence: dict[str, float]


def load_input_file(file_path: str | Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load input data from Excel/CSV/XML/JSON into a dataframe."""
    path = Path(file_path)
    suffix = path.suffix.lower()

    if suffix in {".xlsx", ".xls"}:
        sheets = pd.read_excel(path, sheet_name=None)
        combined = pd.concat(sheets.values(), ignore_index=True)
        metadata = {"source_type": "excel", "sheets": list(sheets.keys())}
        return combined, metadata

    if suffix == ".csv":
        df = pd.read_csv(path, sep=None, engine="python")
        return df, {"source_type": "csv"}

    if suffix == ".json":
        payload = json.loads(path.read_text())
        if isinstance(payload, dict):
            nested_candidates = [v for v in payload.values() if isinstance(v, list)]
            table_data = nested_candidates[0] if nested_candidates else [payload]
            metadata = {
                k: v
                for k, v in payload.items()
                if isinstance(v, (str, int, float, bool))
            }
        elif isinstance(payload, list):
            table_data = payload
            metadata = {}
        else:
            table_data = [{"value": payload}]
            metadata = {}
        return pd.json_normalize(table_data), {"source_type": "json", **metadata}

    if suffix == ".xml":
        root = ET.fromstring(path.read_text())
        rows = []
        for candidate in root.findall(".//*"):
            children = list(candidate)
            if children and all(len(list(child)) == 0 for child in children):
                rows.append({child.tag: child.text for child in children})
        if not rows:
            rows.append({root.tag: root.text})
        return pd.DataFrame(rows), {"source_type": "xml", "root": root.tag}

    raise ValueError(f"Unsupported file type: {suffix}")


def infer_unit(column_name: str, fallback: str = "kWh") -> str:
    match = UNIT_PATTERN.search(column_name)
    return match.group(1).lower() if match else fallback.lower()


def detect_timestamp_column(df: pd.DataFrame) -> str:
    best_column = ""
    best_score = -1.0

    for col in df.columns:
        series = df[col]
        parsed = pd.to_datetime(series, errors="coerce", dayfirst=True, utc=False)
        parse_ratio = parsed.notna().mean() if len(series) else 0.0

        col_score = parse_ratio
        lowered = str(col).lower()
        if any(hint in lowered for hint in TIMESTAMP_HINTS):
            col_score += 0.2

        if col_score > best_score:
            best_score = col_score
            best_column = str(col)

    if not best_column or best_score < 0.4:
        raise ValueError("Could not detect a timestamp column with sufficient confidence")
    return best_column


def detect_energy_column(df: pd.DataFrame, timestamp_column: str) -> tuple[str, str]:
    best_column = ""
    best_score = -1.0

    for col in df.columns:
        if col == timestamp_column:
            continue
        numeric = pd.to_numeric(df[col], errors="coerce")
        numeric_ratio = numeric.notna().mean() if len(numeric) else 0.0

        col_score = numeric_ratio
        lowered = str(col).lower()
        if any(hint in lowered for hint in ENERGY_HINTS):
            col_score += 0.2
        if UNIT_PATTERN.search(lowered):
            col_score += 0.1

        if col_score > best_score:
            best_score = col_score
            best_column = str(col)

    if not best_column or best_score < 0.4:
        raise ValueError("Could not detect an energy/value column with sufficient confidence")

    return best_column, infer_unit(best_column)


def normalize_timeseries(
    df: pd.DataFrame,
    timestamp_column: str,
    energy_column: str,
    energy_unit: str,
    timezone: str = "Europe/Berlin",
) -> pd.DataFrame:
    """Normalize timestamp and energy values to kWh and Europe/Berlin timezone."""
    out = df.copy()
    out["timestamp"] = pd.to_datetime(out[timestamp_column], errors="coerce", dayfirst=True)
    out = out.dropna(subset=["timestamp"])

    if out["timestamp"].dt.tz is None:
        out["timestamp"] = out["timestamp"].dt.tz_localize(timezone, ambiguous="NaT", nonexistent="shift_forward")
    else:
        out["timestamp"] = out["timestamp"].dt.tz_convert(timezone)

    out["energy_raw"] = pd.to_numeric(out[energy_column], errors="coerce")
    out = out.dropna(subset=["energy_raw"])

    sorted_timestamps = out["timestamp"].sort_values()
    resolution_hours = (
        sorted_timestamps.diff().dropna().dt.total_seconds().median() / 3600
        if len(sorted_timestamps) > 1
        else 1.0
    )
    resolution_hours = 1.0 if pd.isna(resolution_hours) or resolution_hours <= 0 else float(resolution_hours)

    unit = energy_unit.lower()
    if unit == "kwh":
        out["energy_kwh"] = out["energy_raw"]
    elif unit == "mwh":
        out["energy_kwh"] = out["energy_raw"] * 1000
    elif unit == "kw":
        out["energy_kwh"] = out["energy_raw"] * resolution_hours
    elif unit == "mw":
        out["energy_kwh"] = out["energy_raw"] * 1000 * resolution_hours
    else:
        out["energy_kwh"] = out["energy_raw"]

    return out[["timestamp", "energy_kwh"]].sort_values("timestamp").reset_index(drop=True)


def build_gdm_json(
    normalized_df: pd.DataFrame,
    metadata: dict[str, Any],
    *,
    market_area: str,
    malo: str,
    commodity: str,
    gas_quality: str | None = None,
    address: str | None = None,
) -> dict[str, Any]:
    final_metadata = {
        **metadata,
        "market_area": market_area,
        "malo": malo,
        "commodity": commodity,
        "gas_quality": gas_quality,
        "address": address,
    }

    missing_mandatory = [
        field for field in MANDATORY_METADATA_FIELDS if not final_metadata.get(field)
    ]

    return {
        "Header": {
            "MaLo": final_metadata["malo"],
            "MarketArea": final_metadata["market_area"],
            "Commodity": final_metadata["commodity"],
            "GasQuality": final_metadata.get("gas_quality"),
            "Address": final_metadata.get("address"),
            "ValidationFlags": {
                "missing_mandatory_fields": missing_mandatory,
                "row_count": len(normalized_df),
            },
        },
        "TimeSeriesCollection": [
            {
                "Timestamp": ts.isoformat(),
                "EnergyKWh": float(value),
            }
            for ts, value in zip(normalized_df["timestamp"], normalized_df["energy_kwh"])
        ],
    }


def extract_load_profile(file_path: str | Path) -> ExtractionResult:
    df, metadata = load_input_file(file_path)
    timestamp_col = detect_timestamp_column(df)
    energy_col, energy_unit = detect_energy_column(df, timestamp_col)

    confidence = {
        "timestamp": float(pd.to_datetime(df[timestamp_col], errors="coerce").notna().mean()),
        "energy": float(pd.to_numeric(df[energy_col], errors="coerce").notna().mean()),
    }

    return ExtractionResult(
        dataframe=df,
        metadata=metadata,
        timestamp_column=timestamp_col,
        energy_column=energy_col,
        energy_unit=energy_unit,
        confidence=confidence,
    )
