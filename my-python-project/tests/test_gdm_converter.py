import json
from pathlib import Path

import pandas as pd

from my_package.gdm_converter import (
    build_gdm_json,
    detect_energy_column,
    detect_timestamp_column,
    extract_load_profile,
    normalize_timeseries,
)


def test_detect_columns_and_normalize_kw_series():
    df = pd.DataFrame(
        {
            "Zeitstempel": ["01.01.2025 00:00", "01.01.2025 01:00", "01.01.2025 02:00"],
            "Load_kW": [100, 110, 120],
            "Unused": ["a", "b", "c"],
        }
    )

    ts_col = detect_timestamp_column(df)
    energy_col, unit = detect_energy_column(df, ts_col)
    normalized = normalize_timeseries(df, ts_col, energy_col, unit)

    assert ts_col == "Zeitstempel"
    assert energy_col == "Load_kW"
    assert unit == "kw"
    assert normalized["energy_kwh"].tolist() == [100.0, 110.0, 120.0]


def test_build_gdm_json_includes_header_and_series():
    normalized = pd.DataFrame(
        {
            "timestamp": pd.to_datetime(["2025-01-01T00:00:00+01:00", "2025-01-01T01:00:00+01:00"]),
            "energy_kwh": [50.0, 55.0],
        }
    )

    result = build_gdm_json(
        normalized,
        metadata={"source_type": "csv"},
        market_area="THE",
        malo="DE0012345678901234567890123456789",
        commodity="Gas",
        gas_quality="H",
        address="Test Street 1",
    )

    assert result["Header"]["MarketArea"] == "THE"
    assert result["Header"]["ValidationFlags"]["row_count"] == 2
    assert len(result["TimeSeriesCollection"]) == 2


def test_extract_load_profile_from_json_file(tmp_path: Path):
    payload = {
        "malo": "DE123",
        "rows": [
            {"timestamp": "2025-01-01T00:00:00", "energy_mwh": 1.2},
            {"timestamp": "2025-01-01T01:00:00", "energy_mwh": 1.1},
        ],
    }
    input_file = tmp_path / "profile.json"
    input_file.write_text(json.dumps(payload))

    extracted = extract_load_profile(input_file)

    assert extracted.timestamp_column == "timestamp"
    assert extracted.energy_column == "energy_mwh"
    assert extracted.energy_unit == "mwh"
    assert extracted.confidence["timestamp"] == 1.0
