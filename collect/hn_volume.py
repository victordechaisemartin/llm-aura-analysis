"""HN Algolia volume report: nbHits per (lab alias, month) across the study.

No comments are downloaded. Used before Phase 3's downloader to check
whether the 150-per-lab-per-week cap in SPEC §3 is realistic.
"""

import pathlib
import time
from datetime import UTC, date, datetime

import httpx
import pandas as pd
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
LABS_YAML = REPO_ROOT / "config" / "labs.yaml"
SETTINGS_YAML = REPO_ROOT / "config" / "settings.yaml"
OUT_CSV = REPO_ROOT / "data" / "private" / "hn_volume.csv"

ALGOLIA_URL = "https://hn.algolia.com/api/v1/search_by_date"
REQUEST_PAUSE_SECONDS = 0.1


def _study_start() -> date:
    with SETTINGS_YAML.open() as f:
        return date.fromisoformat(str(yaml.safe_load(f)["study_start"]))


def _aliases() -> list[tuple[str, str]]:
    with LABS_YAML.open() as f:
        data = yaml.safe_load(f)
    out: list[tuple[str, str]] = []
    for lab_id, info in data["labs"].items():
        for alias in info.get("search_aliases") or []:
            out.append((lab_id, alias))
    return out


def _months(start: date, end: date):
    cur = date(start.year, start.month, 1)
    while cur <= end:
        nxt = date(cur.year + (cur.month == 12), 1 if cur.month == 12 else cur.month + 1, 1)
        yield cur, nxt
        cur = nxt


def _unix(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp())


def fetch_nbhits(
    query: str, start: date, end: date, *, client: httpx.Client | None = None
) -> int:
    owned = client is None
    client = client or httpx.Client(timeout=30.0)
    try:
        r = client.get(
            ALGOLIA_URL,
            params={
                "query": query,
                "tags": "comment",
                "typoTolerance": "false",
                "numericFilters": f"created_at_i>={_unix(start)},created_at_i<{_unix(end)}",
                "hitsPerPage": 1,
            },
        )
        r.raise_for_status()
        return int(r.json()["nbHits"])
    finally:
        if owned:
            client.close()


def pivot_by_lab(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby(["lab", "month"], as_index=False)["nbHits"].sum()
          .pivot(index="month", columns="lab", values="nbHits")
          .fillna(0)
          .astype(int)
    )


def main() -> None:
    rows = []
    with httpx.Client(timeout=30.0) as client:
        for month_start, month_end in _months(_study_start(), date.today()):
            for lab_id, alias in _aliases():
                nb = fetch_nbhits(alias, month_start, month_end, client=client)
                rows.append({"month": month_start, "lab": lab_id, "alias": alias, "nbHits": nb})
                time.sleep(REQUEST_PAUSE_SECONDS)
    df = pd.DataFrame(rows)
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_CSV, index=False)
    print(f"Wrote {OUT_CSV} ({len(df)} rows)")
    print()
    print("Monthly comments per lab (sum across aliases; double-counts comments with multiple aliases):")
    print(pivot_by_lab(df).to_string())


if __name__ == "__main__":
    main()
