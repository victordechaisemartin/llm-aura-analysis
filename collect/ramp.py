"""Fetch Ramp AI Index monthly series from FRED; save raw; build parquet.

Series IDs come from SPEC section 2. Google is not included (Ramp does not
publish a Google-AI series). Missing observations (value ".") are dropped.
"""

import json
import os
import pathlib
import time
from datetime import date

import httpx
import pandas as pd
from dotenv import load_dotenv

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "ramp"
OUT_PATH = REPO_ROOT / "data" / "private" / "ramp_monthly.parquet"
FRED_URL = "https://api.stlouisfed.org/fred/series/observations"
SERIES_TO_LAB = {
    "RAMPAIOPENAI": "openai",
    "RAMPAIANTHROPIC": "anthropic",
    "RAMPAIXAI": "xai",
}
REQUEST_PAUSE_SECONDS = 1.0


def fetch_series(
    series_id: str,
    *,
    out_dir: pathlib.Path = RAW_DIR,
    client: httpx.Client | None = None,
) -> pathlib.Path:
    api_key = os.environ["FRED_API_KEY"]
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"fred_{series_id}.json"
    params = {"api_key": api_key, "series_id": series_id, "file_type": "json"}
    owned = client is None
    client = client or httpx.Client(timeout=60.0)
    try:
        r = client.get(FRED_URL, params=params)
        r.raise_for_status()
        payload = r.json()
    finally:
        if owned:
            client.close()
    out_path.write_text(json.dumps(payload))
    return out_path


def build_monthly(raw_dir: pathlib.Path = RAW_DIR) -> pd.DataFrame:
    rows: list[dict] = []
    for series_id, lab_id in SERIES_TO_LAB.items():
        fp = pathlib.Path(raw_dir) / f"fred_{series_id}.json"
        if not fp.exists():
            continue
        payload = json.loads(fp.read_text())
        for obs in payload.get("observations", []):
            value = obs.get("value", "")
            if value in ("", "."):
                continue
            rows.append({
                "month": date.fromisoformat(obs["date"]),
                "lab": lab_id,
                "value": float(value),
            })
    if not rows:
        return pd.DataFrame(columns=["month", "lab", "value"])
    return pd.DataFrame(rows).sort_values(["month", "lab"]).reset_index(drop=True)


def main() -> None:
    load_dotenv()
    for sid in SERIES_TO_LAB:
        fetch_series(sid)
        time.sleep(REQUEST_PAUSE_SECONDS)
    out = build_monthly()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH} ({len(out)} rows)")


if __name__ == "__main__":
    main()
