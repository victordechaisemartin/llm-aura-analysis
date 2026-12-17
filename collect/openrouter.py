"""Fetch daily OpenRouter rankings in <=366-day windows; save raw JSON.

Idempotent: a window whose JSON file already exists is skipped.
Rate limit: a 2 s pause between requests stays well below 30/min; the 500/day
cap is not a concern for the handful of windows this workload needs.

Endpoint shape: the public API reference does not document
`/api/v1/datasets/rankings-daily`, but an unauthenticated call returns 401
(not 404), so the endpoint exists. The response shape here follows SPEC
section 2; if the live response differs, adjust and log in `docs/DECISIONS.md`.
"""

import json
import os
import pathlib
import time
from datetime import UTC, date, datetime, timedelta

import httpx
import yaml
from dotenv import load_dotenv

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SETTINGS_YAML = REPO_ROOT / "config" / "settings.yaml"
DEFAULT_RAW = REPO_ROOT / "data" / "raw" / "openrouter"

BASE_URL = "https://openrouter.ai/api/v1/datasets/rankings-daily"
WINDOW_DAYS = 365
REQUEST_PAUSE_SECONDS = 2.0


def _study_start() -> date:
    with SETTINGS_YAML.open() as f:
        return date.fromisoformat(str(yaml.safe_load(f)["study_start"]))


def _windows(start: date, end: date, size_days: int = WINDOW_DAYS) -> list[tuple[date, date]]:
    out: list[tuple[date, date]] = []
    cur = start
    while cur <= end:
        w_end = min(cur + timedelta(days=size_days - 1), end)
        out.append((cur, w_end))
        cur = w_end + timedelta(days=1)
    return out


def fetch_window(
    start: date,
    end: date,
    *,
    context_bucket: bool = False,
    out_dir: pathlib.Path = DEFAULT_RAW,
    client: httpx.Client | None = None,
) -> pathlib.Path:
    api_key = os.environ["OPENROUTER_API_KEY"]
    suffix = "_ctx" if context_bucket else ""
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"rankings_{start.isoformat()}_{end.isoformat()}{suffix}.json"
    if out_path.exists():
        return out_path
    params: dict[str, str] = {"start_date": start.isoformat(), "end_date": end.isoformat()}
    if context_bucket:
        # shortcut: the v1 response has no context_bucket column with this param;
        # Phase 9 will resolve the real endpoint or param for the prompt-size test.
        params["dimensions"] = "context_bucket"
    headers = {"Authorization": f"Bearer {api_key}"}
    owned = client is None
    client = client or httpx.Client(timeout=60.0)
    try:
        r = client.get(BASE_URL, params=params, headers=headers)
        r.raise_for_status()
        payload = r.json()
    finally:
        if owned:
            client.close()
    payload["_as_of"] = datetime.now(UTC).isoformat()
    out_path.write_text(json.dumps(payload))
    return out_path


def main() -> None:
    load_dotenv()
    start = _study_start()
    today = date.today()
    for s, e in _windows(start, today):
        fetch_window(s, e)
        time.sleep(REQUEST_PAUSE_SECONDS)
        fetch_window(s, e, context_bucket=True)
        time.sleep(REQUEST_PAUSE_SECONDS)


if __name__ == "__main__":
    main()
