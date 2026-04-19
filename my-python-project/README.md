# SEFE Load Profile Conversion PoC

## Overview
This repository now includes a **proof-of-concept backend converter** for SEFE tender load profiles.
The converter is designed to ingest heterogeneous customer files (Excel, CSV, XML, JSON), infer time-series structure, normalize time and energy values, and produce a SEFE-style GDM JSON payload.

## Implemented PoC Scope
The module `my_package.gdm_converter` currently provides:

- Multi-format ingestion (`.xlsx/.xls`, `.csv`, `.xml`, `.json`)
- Heuristic detection of timestamp and energy columns
- Unit detection and normalization to `kWh`
- Timezone normalization to `Europe/Berlin`
- Generation of a GDM-style JSON object with Header + TimeSeriesCollection
- Validation flags for missing mandatory metadata

## Architecture Roadmap
A staged delivery approach is used:

1. **Phase 1 (Feasibility)**
   - Build representative corpus
   - Validate extraction accuracy and schema compliance
2. **Phase 2 (Backend hardening)**
   - Hybrid LLM + deterministic rules
   - Confidence scoring and regression suite
3. **Phase 3 (Modern UI)**
   - Upload, review, metadata completion, anomaly display
4. **Phase 4 (Integration)**
   - CRM push, guided workflow, monitoring and continuous improvement

## Usage Example

```python
from my_package.gdm_converter import extract_load_profile, normalize_timeseries, build_gdm_json

extracted = extract_load_profile("input_profile.csv")
normalized = normalize_timeseries(
    extracted.dataframe,
    extracted.timestamp_column,
    extracted.energy_column,
    extracted.energy_unit,
)

gdm_json = build_gdm_json(
    normalized,
    metadata=extracted.metadata,
    market_area="THE",
    malo="DE0012345678901234567890123456789",
    commodity="Gas",
    gas_quality="H",
)
```

## Running Tests

```bash
pytest -q
```
