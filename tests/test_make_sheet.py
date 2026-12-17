from datetime import UTC, date, datetime, timedelta

import pandas as pd
import pytest
from openpyxl import load_workbook

from gold import make_sheet


@pytest.fixture
def fake_raw(tmp_path, monkeypatch):
    """A raw/hackernews dir with enough comments per pilot lab to hit PER_LAB=80."""
    labs = ["openai", "anthropic", "google", "deepseek", "xai"]
    rows = []
    cid = 1
    # 120 comments per lab in one week, 120 distinct authors → sample yields 120/lab ≥ 80.
    ts = int(datetime(2025, 1, 6, 1, tzinfo=UTC).timestamp())
    for lab in labs:
        for i in range(120):
            rows.append({
                "comment_id": cid, "story_id": 1, "story_title": f"title for {lab}",
                "created_at_i": ts + cid, "comment_text": f"body #{cid} about {lab}",
                "author_hash": f"{lab}_auth_{i:04d}", "labs": [lab],
            })
            cid += 1
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    pd.DataFrame(rows).to_parquet(raw_dir / "comments_2025-01.parquet", index=False)
    monkeypatch.setattr(make_sheet, "GOLD_DIR", tmp_path / "gold")
    monkeypatch.setattr(make_sheet, "PRIVATE_DIR", tmp_path / "gold" / "private")
    monkeypatch.setattr(make_sheet, "MANIFEST_PATH", tmp_path / "gold" / "private" / "manifest.csv")
    monkeypatch.setattr(make_sheet, "STAMP_PATH", tmp_path / "gold" / "private" / "stamp.txt")
    return raw_dir


def test_build_shape_and_no_group_in_sheet(fake_raw, tmp_path):
    out = make_sheet.build(
        raw_dir=fake_raw,
        out_path=tmp_path / "first.xlsx",
        manifest_path=make_sheet.MANIFEST_PATH,
    )
    manifest = pd.read_csv(make_sheet.MANIFEST_PATH)
    assert len(manifest) == 5 * make_sheet.PER_LAB == 400
    assert manifest.groupby("lab").size().eq(make_sheet.PER_LAB).all()
    assert manifest["group"].value_counts().to_dict() == {"test": 250, "tune": 150}
    wb = load_workbook(out)
    ws = wb.active
    header = [c.value for c in ws[1]]
    assert header == make_sheet.SHEET_COLUMNS
    assert "group" not in header
    assert ws.max_row == 401  # header + 400


def test_build_deterministic(fake_raw, tmp_path):
    make_sheet.build(raw_dir=fake_raw, out_path=tmp_path / "a.xlsx",
                     manifest_path=tmp_path / "a.csv")
    a = pd.read_csv(tmp_path / "a.csv")
    make_sheet.build(raw_dir=fake_raw, out_path=tmp_path / "b.xlsx",
                     manifest_path=tmp_path / "b.csv")
    b = pd.read_csv(tmp_path / "b.csv")
    pd.testing.assert_frame_equal(a, b)


def _fill_sheet(path, manifest, labels=None):
    wb = load_workbook(path)
    ws = wb.active
    header = [c.value for c in ws[1]]
    idx = {name: header.index(name) for name in header}
    labels = labels or {}
    for row_i in range(2, ws.max_row + 1):
        cid = ws.cell(row_i, idx["comment_id"] + 1).value
        rel, topics = labels.get(int(cid), ("yes", {"trust": "positive"}))
        ws.cell(row_i, idx["relevant"] + 1).value = rel
        for t in make_sheet.TOPICS:
            if t in topics:
                ws.cell(row_i, idx[t] + 1).value = topics[t]
    wb.save(path)


def test_validate_clean_stamps(fake_raw, tmp_path):
    xlsx = tmp_path / "first.xlsx"
    make_sheet.build(raw_dir=fake_raw, out_path=xlsx, manifest_path=make_sheet.MANIFEST_PATH)
    manifest = pd.read_csv(make_sheet.MANIFEST_PATH)
    _fill_sheet(xlsx, manifest)
    problems = make_sheet.validate(xlsx, manifest_path=make_sheet.MANIFEST_PATH,
                                   stamp_path=make_sheet.STAMP_PATH, today=date(2027, 1, 20))
    assert problems == []
    assert make_sheet.STAMP_PATH.read_text() == "2027-01-20"


def test_validate_catches_bad_rows(fake_raw, tmp_path):
    xlsx = tmp_path / "first.xlsx"
    make_sheet.build(raw_dir=fake_raw, out_path=xlsx, manifest_path=make_sheet.MANIFEST_PATH)
    manifest = pd.read_csv(make_sheet.MANIFEST_PATH)
    bad = {
        int(manifest.iloc[0]["comment_id"]): ("maybe", {}),  # invalid relevant
        int(manifest.iloc[1]["comment_id"]): ("yes", {"trust": "mixed"}),  # bad label
        int(manifest.iloc[2]["comment_id"]): ("no", {"trust": "negative"}),  # not-relevant + topic
    }
    _fill_sheet(xlsx, manifest, labels=bad)
    problems = make_sheet.validate(xlsx, manifest_path=make_sheet.MANIFEST_PATH,
                                   stamp_path=make_sheet.STAMP_PATH)
    joined = "\n".join(problems)
    assert "relevant='maybe'" in joined
    assert "trust='mixed'" in joined
    assert "relevant=no but trust='negative'" in joined
    assert not make_sheet.STAMP_PATH.exists()


def test_second_gated_by_10_days(fake_raw, tmp_path):
    make_sheet.build(raw_dir=fake_raw, out_path=tmp_path / "first.xlsx",
                     manifest_path=make_sheet.MANIFEST_PATH)
    with pytest.raises(RuntimeError, match="completion stamp"):
        make_sheet.second(out_path=tmp_path / "second.xlsx",
                          manifest_path=make_sheet.MANIFEST_PATH,
                          stamp_path=make_sheet.STAMP_PATH)
    make_sheet.STAMP_PATH.parent.mkdir(parents=True, exist_ok=True)
    make_sheet.STAMP_PATH.write_text("2027-01-20")
    with pytest.raises(RuntimeError, match="9 days ago"):
        make_sheet.second(out_path=tmp_path / "second.xlsx",
                          manifest_path=make_sheet.MANIFEST_PATH,
                          stamp_path=make_sheet.STAMP_PATH,
                          today=date(2027, 1, 20) + timedelta(days=9))
    make_sheet.second(out_path=tmp_path / "second.xlsx",
                      manifest_path=make_sheet.MANIFEST_PATH,
                      stamp_path=make_sheet.STAMP_PATH,
                      today=date(2027, 1, 20) + timedelta(days=10))
    wb = load_workbook(tmp_path / "second.xlsx")
    ws = wb.active
    assert ws.max_row == make_sheet.SECOND_N + 1


def test_second_row_order_differs_from_first(fake_raw, tmp_path):
    make_sheet.build(raw_dir=fake_raw, out_path=tmp_path / "first.xlsx",
                     manifest_path=make_sheet.MANIFEST_PATH)
    make_sheet.second(out_path=tmp_path / "second.xlsx",
                      manifest_path=make_sheet.MANIFEST_PATH,
                      stamp_path=make_sheet.STAMP_PATH, force=True)
    manifest = pd.read_csv(make_sheet.MANIFEST_PATH)
    second_wb = load_workbook(tmp_path / "second.xlsx")
    ws = second_wb.active
    header = [c.value for c in ws[1]]
    cid_col = header.index("comment_id")
    second_cids = [ws.cell(r, cid_col + 1).value for r in range(2, ws.max_row + 1)]
    first_order = manifest.sort_values("row_id")["comment_id"].tolist()
    # second's cids are a subset of first's; order must not be the first's order.
    first_position = {cid: i for i, cid in enumerate(first_order)}
    second_positions = [first_position[c] for c in second_cids]
    assert second_positions != sorted(second_positions)
