import json
from pathlib import Path

import httpx
import pytest
import respx

from collect import hackernews

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "hn_algolia_hits.json").read_text()
)


def test_clean_html_strips_tags_and_decodes_entities():
    text = "<p>Hello <i>world</i> &amp; <code>code</code></p>"
    assert hackernews.clean_html(text) == "Hello world & code"


def test_hash_author_is_salted_and_deterministic(monkeypatch):
    monkeypatch.setenv("HASH_SALT", "salt-one")
    h1 = hackernews.hash_author("alice")
    assert hackernews.hash_author("alice") == h1
    monkeypatch.setenv("HASH_SALT", "salt-two")
    assert hackernews.hash_author("alice") != h1
    assert len(h1) == 16  # truncated hex


def test_process_hit_drops_unmatched_and_hashes_author(monkeypatch):
    monkeypatch.setenv("HASH_SALT", "test-salt")
    # Hit 1: Claude → anthropic
    row = hackernews.process_hit(FIXTURE["hits"][0])
    assert row is not None
    assert row["labs"] == ["anthropic"]
    assert row["author_hash"] != "alice"
    assert "alice" not in row["author_hash"]
    assert "<" not in row["comment_text"]
    # Hit 3: Opus codec only → no AI context → no lab → dropped
    assert hackernews.process_hit(FIXTURE["hits"][2]) is None


@respx.mock
def test_crawl_window_returns_hits_when_below_cap():
    respx.get(hackernews.ALGOLIA_URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    with httpx.Client() as client:
        hits = hackernews.crawl_window(client, "Claude", 1_736_121_600, 1_736_380_800)
    assert len(hits) == 3


@respx.mock
def test_crawl_window_raises_on_mismatch():
    bad = {**FIXTURE, "nbHits": 5}  # claims 5 but hits only has 3
    respx.get(hackernews.ALGOLIA_URL).mock(return_value=httpx.Response(200, json=bad))
    with httpx.Client() as client, pytest.raises(RuntimeError, match="HN mismatch"):
        hackernews.crawl_window(client, "Claude", 1_736_121_600, 1_736_380_800)


@respx.mock
def test_crawl_window_splits_when_at_cap():
    # First call (full range) returns nbHits=1000 (at cap → must split).
    # Subsequent calls (halves) return nbHits=1 so they terminate.
    at_cap = {**FIXTURE, "nbHits": 1000}
    small = {"hits": [], "nbHits": 0, "page": 0, "nbPages": 0, "hitsPerPage": 1000,
             "processingTimeMS": 1, "query": "Claude"}
    route = respx.get(hackernews.ALGOLIA_URL).mock(side_effect=[
        httpx.Response(200, json=at_cap),
        httpx.Response(200, json=small),
        httpx.Response(200, json=small),
    ])
    with httpx.Client() as client:
        hackernews.crawl_window(client, "Claude", 0, 86400)  # 1-day window, >3600s so splits
    assert route.call_count == 3


@respx.mock
def test_collect_month_writes_parquet_without_plain_username(tmp_path, monkeypatch):
    import datetime as dt

    import pandas as pd
    monkeypatch.setenv("HASH_SALT", "test-salt")
    respx.get(hackernews.ALGOLIA_URL).mock(return_value=httpx.Response(200, json=FIXTURE))
    with httpx.Client() as client:
        df = hackernews.collect_month(
            client, month_start=dt.date(2025, 1, 1), month_end=dt.date(2025, 2, 1),
            aliases=["Claude"],
        )
    out = tmp_path / "comments_2025-01.parquet"
    df.to_parquet(out, index=False)
    saved = pd.read_parquet(out)
    assert "author" not in saved.columns
    assert "author_hash" in saved.columns
    blob = saved.to_string() + " ".join(saved["comment_text"].tolist())
    for author in ("alice", "bob", "carol"):
        assert author not in blob
