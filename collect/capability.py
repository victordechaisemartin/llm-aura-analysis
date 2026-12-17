"""Save a dated snapshot of the Artificial Analysis free language-model list.

SPEC section 2 names the v1 API, which returns 410 Gone from 2026-12-16.
Moved to v2 (`/api/v2/data/language/models/free`, `x-api-key` header);
see `docs/DECISIONS.md`.

Run this daily (or at least weekly) from today onwards: Artificial Analysis
publishes no history, so each missed day is lost. Phase 8 attempts recovery
via the Internet Archive.
"""

import json
import os
import pathlib
from datetime import date

import httpx
from dotenv import load_dotenv

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "data" / "raw" / "capability"
AA_URL = "https://artificialanalysis.ai/api/v2/language/models/free"


def save_snapshot(
    *,
    out_dir: pathlib.Path = RAW_DIR,
    client: httpx.Client | None = None,
) -> pathlib.Path:
    api_key = os.environ["ARTIFICIAL_ANALYSIS_API_KEY"]
    out_dir = pathlib.Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"aa_language_models_{date.today().isoformat()}.json"
    if out_path.exists():
        return out_path
    owned = client is None
    client = client or httpx.Client(timeout=60.0)
    try:
        all_data: list = []
        envelope: dict | None = None
        page = 1
        while True:
            r = client.get(AA_URL, params={"page": page}, headers={"x-api-key": api_key})
            if r.status_code >= 400:
                raise RuntimeError(f"AA {r.status_code} on {AA_URL}: {r.text[:500]}")
            payload = r.json()
            if envelope is None:
                envelope = payload
            all_data.extend(payload.get("data", []))
            total_pages = (payload.get("pagination") or {}).get("total_pages", 1)
            if page >= total_pages:
                break
            page += 1
    finally:
        if owned:
            client.close()
    assert envelope is not None
    envelope["data"] = all_data
    out_path.write_text(json.dumps(envelope))
    return out_path


def main() -> None:
    load_dotenv()
    p = save_snapshot()
    print(f"Wrote {p}")


if __name__ == "__main__":
    main()
