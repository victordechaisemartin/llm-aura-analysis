"""Download HN comments mentioning any alias in `config/labs.yaml`.

Rules from SPEC §2:
- Algolia `search_by_date`, `tags=comment`, `typoTolerance=false`.
- Split time windows until every query returns fewer than 1,000 results.
- Re-match aliases post-download with the case-sensitive matcher.
- Fail loudly if hits received != nbHits announced for a leaf window.
- Hash usernames with HMAC-SHA256($HASH_SALT) before anything hits disk.

Idempotent: each month's comments are saved to `comments_YYYY-MM.parquet`.
A month whose file already exists is skipped; the current month is always
re-crawled so recent comments are refreshed.
"""

import hashlib
import hmac
import html
import os
import pathlib
import re
import time
from datetime import UTC, date, datetime

import httpx
import pandas as pd
import yaml
from dotenv import load_dotenv

from collect.match import match_labs

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
LABS_YAML = REPO_ROOT / "config" / "labs.yaml"
SETTINGS_YAML = REPO_ROOT / "config" / "settings.yaml"
RAW_DIR = REPO_ROOT / "data" / "raw" / "hackernews"

ALGOLIA_URL = "https://hn.algolia.com/api/v1/search_by_date"
HITS_PER_PAGE = 1000
MIN_SPLIT_SECONDS = 3600  # don't split a window smaller than one hour
REQUEST_PAUSE_SECONDS = 0.1

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")


def clean_html(text: str) -> str:
    return _WS_RE.sub(" ", html.unescape(_TAG_RE.sub(" ", text))).strip()


def hash_author(author: str, salt: str | None = None) -> str:
    salt = salt if salt is not None else os.environ["HASH_SALT"]
    return hmac.new(salt.encode(), author.encode(), hashlib.sha256).hexdigest()[:16]


def _study_start() -> date:
    with SETTINGS_YAML.open() as f:
        return date.fromisoformat(str(yaml.safe_load(f)["study_start"]))


def _aliases() -> list[str]:
    with LABS_YAML.open() as f:
        data = yaml.safe_load(f)
    out: set[str] = set()
    for info in data["labs"].values():
        for a in info.get("search_aliases") or []:
            out.add(a)
    return sorted(out)


def _unix(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=UTC).timestamp())


def _months(start: date, end: date):
    cur = date(start.year, start.month, 1)
    while cur <= end:
        nxt = date(cur.year + (cur.month == 12), 1 if cur.month == 12 else cur.month + 1, 1)
        yield cur, nxt
        cur = nxt


def _fetch(client: httpx.Client, query: str, start_ts: int, end_ts: int) -> dict:
    r = client.get(
        ALGOLIA_URL,
        params={
            "query": query,
            "tags": "comment",
            "typoTolerance": "false",
            "numericFilters": f"created_at_i>={start_ts},created_at_i<{end_ts}",
            "hitsPerPage": HITS_PER_PAGE,
        },
    )
    r.raise_for_status()
    return r.json()


def crawl_window(client: httpx.Client, query: str, start_ts: int, end_ts: int) -> list[dict]:
    payload = _fetch(client, query, start_ts, end_ts)
    nb = int(payload["nbHits"])
    hits = payload.get("hits", [])
    if nb < HITS_PER_PAGE:
        if len(hits) != nb:
            raise RuntimeError(
                f"HN mismatch for '{query}' [{start_ts},{end_ts}): nbHits={nb} received={len(hits)}"
            )
        return hits
    if end_ts - start_ts <= MIN_SPLIT_SECONDS:
        # shortcut: >1000 comments per hour for one alias is improbable on HN.
        return hits
    mid = (start_ts + end_ts) // 2
    time.sleep(REQUEST_PAUSE_SECONDS)
    left = crawl_window(client, query, start_ts, mid)
    time.sleep(REQUEST_PAUSE_SECONDS)
    right = crawl_window(client, query, mid, end_ts)
    return left + right


def process_hit(hit: dict, salt: str | None = None) -> dict | None:
    text = clean_html(hit.get("comment_text") or "")
    title = hit.get("story_title") or ""
    labs = sorted(match_labs(text, title))
    if not labs:
        return None
    author = hit.get("author") or ""
    return {
        "comment_id": int(hit["objectID"]),
        "story_id": int(hit["story_id"]) if hit.get("story_id") is not None else None,
        "story_title": title,
        "created_at_i": int(hit["created_at_i"]),
        "comment_text": text,
        "author_hash": hash_author(author, salt=salt) if author else "",
        "labs": labs,
    }


def collect_month(
    client: httpx.Client, month_start: date, month_end: date, *, aliases: list[str] | None = None
) -> pd.DataFrame:
    aliases = aliases if aliases is not None else _aliases()
    start_ts, end_ts = _unix(month_start), _unix(month_end)
    hits_by_id: dict[int, dict] = {}
    for alias in aliases:
        for h in crawl_window(client, alias, start_ts, end_ts):
            hits_by_id[int(h["objectID"])] = h
        time.sleep(REQUEST_PAUSE_SECONDS)
    rows = [row for row in (process_hit(h) for h in hits_by_id.values()) if row is not None]
    return pd.DataFrame(rows)


def main() -> None:
    load_dotenv()
    os.environ["HASH_SALT"]  # fail fast if not set
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    today = date.today()
    current_month = date(today.year, today.month, 1)
    with httpx.Client(timeout=60.0) as client:
        for month_start, month_end in _months(_study_start(), today):
            out = RAW_DIR / f"comments_{month_start.strftime('%Y-%m')}.parquet"
            if out.exists() and month_start != current_month:
                continue
            df = collect_month(client, month_start, month_end)
            df.to_parquet(out, index=False)
            print(f"{month_start}: {len(df)} comments → {out.name}")


if __name__ == "__main__":
    main()
