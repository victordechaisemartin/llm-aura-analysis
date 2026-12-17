from datetime import UTC, date, datetime

import pandas as pd
import pytest

from score.sample import build_sample
from score.sample_summary import summary


def _mk_comments(n_per_lab_week: int, labs=("openai", "anthropic"), weeks=(date(2025, 1, 6),)):
    rows = []
    comment_id = 1
    for lab in labs:
        for week in weeks:
            ts = int(datetime(week.year, week.month, week.day, tzinfo=UTC).timestamp()) + 3600
            for i in range(n_per_lab_week):
                rows.append({
                    "comment_id": comment_id,
                    "story_id": 100,
                    "story_title": "title",
                    "created_at_i": ts + i,
                    "comment_text": "text",
                    "author_hash": f"auth{i:04d}",
                    "labs": [lab],
                })
                comment_id += 1
    return pd.DataFrame(rows)


@pytest.fixture
def fake_raw(tmp_path):
    df = _mk_comments(200)
    (tmp_path).mkdir(exist_ok=True)
    df.to_parquet(tmp_path / "comments_2025-01.parquet", index=False)
    return tmp_path


def test_cap_respected(fake_raw):
    s = build_sample(raw_dir=fake_raw, seed=42, cap=150)
    counts = s.groupby(["lab", "week"]).size()
    assert (counts <= 150).all()
    assert (counts == 150).all()  # 200 unique authors per (lab, week) → cap binds at 150


def test_sample_is_deterministic(fake_raw):
    s1 = build_sample(raw_dir=fake_raw, seed=42, cap=150)
    s2 = build_sample(raw_dir=fake_raw, seed=42, cap=150)
    pd.testing.assert_frame_equal(s1, s2)


def test_different_seed_gives_different_sample(fake_raw):
    s1 = build_sample(raw_dir=fake_raw, seed=42, cap=150)
    s2 = build_sample(raw_dir=fake_raw, seed=1, cap=150)
    assert set(zip(s1["comment_id"], s1["lab"])) != set(zip(s2["comment_id"], s2["lab"]))


def test_one_comment_per_account_per_lab_week(tmp_path):
    # Build a fixture with 2 comments per author in the same (lab, week).
    rows = []
    ts = int(datetime(2025, 1, 6, 1, tzinfo=UTC).timestamp())
    cid = 1
    for author_i in range(10):
        for _ in range(2):  # two comments each
            rows.append({
                "comment_id": cid, "story_id": 1, "story_title": "t",
                "created_at_i": ts + cid, "comment_text": "x",
                "author_hash": f"auth{author_i}", "labs": ["openai"],
            })
            cid += 1
    pd.DataFrame(rows).to_parquet(tmp_path / "comments_2025-01.parquet", index=False)
    s = build_sample(raw_dir=tmp_path, seed=42, cap=150)
    # Join back to check at most one per author per (lab, week).
    full = pd.read_parquet(tmp_path / "comments_2025-01.parquet")
    merged = s.merge(full[["comment_id", "author_hash"]], on="comment_id")
    counts = merged.groupby(["lab", "week", "author_hash"]).size()
    assert (counts == 1).all()
    assert len(s) == 10  # 10 distinct authors, cap 150, so all 10 picked


def test_summary_counts_per_lab_month(fake_raw):
    out = summary(raw_dir=fake_raw)
    assert set(out.columns) == {"lab", "month", "comments", "accounts", "sampled_pairs"}
    openai = out[out["lab"] == "openai"].iloc[0]
    assert openai["comments"] == 200
    assert openai["accounts"] == 200
    assert openai["sampled_pairs"] == 150
