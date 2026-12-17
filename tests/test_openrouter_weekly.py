import datetime as dt
from pathlib import Path

import pandas as pd
import pytest

from collect.openrouter_summary import summary
from collect.openrouter_weekly import build_weekly

FIXTURE = Path(__file__).parent / "fixtures" / "openrouter_rankings_sample.json"


@pytest.fixture
def raw_dir(tmp_path):
    (tmp_path / "rankings_2025-01-06_2025-01-13.json").write_text(FIXTURE.read_text())
    return tmp_path


def test_shares_sum_to_one_per_week(raw_dir):
    df = build_weekly(raw_dir=raw_dir)
    assert not df.empty
    for week, g in df.groupby("week"):
        total = g["share"].sum(skipna=True)
        total_paid = g["share_paid_only"].sum(skipna=True)
        assert abs(total - 1.0) < 1e-6, f"week {week}: share sum={total}"
        assert abs(total_paid - 1.0) < 1e-6, f"week {week}: share_paid_only sum={total_paid}"


def test_absent_lab_is_nan(raw_dir):
    df = build_weekly(raw_dir=raw_dir)
    for lab in ("anthropic", "google", "xai"):
        rows = df[df["entity"] == lab]
        assert len(rows) == 1  # one row per week, one week kept
        row = rows.iloc[0]
        assert pd.isna(row["tokens"])
        assert pd.isna(row["share"])
        assert pd.isna(row["share_paid_only"])


def test_incomplete_week_dropped(raw_dir):
    df = build_weekly(raw_dir=raw_dir)
    weeks = set(df["week"].tolist())
    assert dt.date(2025, 1, 6) in weeks
    assert dt.date(2025, 1, 13) not in weeks  # only one day, incomplete


def test_processor_is_idempotent(raw_dir):
    df1 = build_weekly(raw_dir=raw_dir)
    df2 = build_weekly(raw_dir=raw_dir)
    pd.testing.assert_frame_equal(df1, df2)


def test_summary_mentions_missing_labs_and_unmapped(raw_dir):
    df = build_weekly(raw_dir=raw_dir)
    s = summary(df)
    assert "Weeks covered: 1" in s
    assert "xai: 1" in s
    assert "anthropic: 1" in s
    assert "google: 1" in s
    assert "Unmapped share:" in s
