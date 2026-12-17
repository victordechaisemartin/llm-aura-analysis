"""Build the hand-labelling sheet, its second pass, and validate filled sheets.

SPEC §7 and PLAN Phase 4.

Subcommands (see `python -m gold.make_sheet --help`):
  build          Write the 400-row Excel (80 per pilot lab) + a private manifest.
  second         Write the 100-row second-pass Excel. Refuses to run unless the
                 first sheet's completion stamp exists and is at least 10 days old.
  validate PATH  Read a filled sheet, report bad rows, and (if clean) stamp
                 the first-sheet completion date.

The sheet never contains model labels, split assignments, or any derived signal.
Everything private (manifest, split, completion stamp) lives under `gold/private/`,
which is gitignored.
"""

from __future__ import annotations

import argparse
import pathlib
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import yaml
from openpyxl import Workbook, load_workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from score.sample import build_sample, load_comments

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SETTINGS_YAML = REPO_ROOT / "config" / "settings.yaml"
LABS_YAML = REPO_ROOT / "config" / "labs.yaml"
GOLD_DIR = REPO_ROOT / "gold"
PRIVATE_DIR = GOLD_DIR / "private"
MANIFEST_PATH = PRIVATE_DIR / "manifest.csv"
STAMP_PATH = PRIVATE_DIR / "first_sheet_completed.txt"
FIRST_XLSX = GOLD_DIR / "hand_labels_400.xlsx"
SECOND_XLSX = GOLD_DIR / "hand_labels_second_100.xlsx"

PER_LAB = 80
TUNE_N = 150
TEST_N = 250
SECOND_N = 100
SECOND_GATE_DAYS = 10
TOPICS = ["communication", "trust", "enthusiasm", "capability", "price_limits"]
LABEL_CHOICES = ["positive", "neutral", "negative"]
RELEVANT_CHOICES = ["yes", "no"]
SHEET_COLUMNS = [
    "row_id", "comment_id", "lab", "story_title", "comment",
    "relevant", *TOPICS, "notes",
]


def _seed() -> int:
    return int(yaml.safe_load(SETTINGS_YAML.read_text())["seed"])


def _pilot_labs() -> list[str]:
    return list(yaml.safe_load(LABS_YAML.read_text())["labs"].keys())


def _draw_rows(raw_dir: pathlib.Path | None, seed: int) -> pd.DataFrame:
    """Pick 80 (comment, lab) pairs per pilot lab, join in story title and comment text."""
    sample = build_sample() if raw_dir is None else build_sample(raw_dir=raw_dir)
    comments = load_comments() if raw_dir is None else load_comments(raw_dir)
    rng = np.random.default_rng(seed)
    labs = _pilot_labs()
    picks: list[pd.DataFrame] = []
    for lab in labs:
        in_lab = sample[sample["lab"] == lab].reset_index(drop=True)
        if len(in_lab) < PER_LAB:
            raise RuntimeError(f"only {len(in_lab)} sampled pairs for lab={lab}, need {PER_LAB}")
        idx = rng.choice(len(in_lab), size=PER_LAB, replace=False)
        picks.append(in_lab.iloc[idx])
    chosen = pd.concat(picks, ignore_index=True)
    text_cols = comments[["comment_id", "story_title", "comment_text"]].drop_duplicates("comment_id")
    out = chosen.merge(text_cols, on="comment_id", how="left")
    out = out.rename(columns={"comment_text": "comment"})
    missing = out[out["comment"].isna()]
    if len(missing):
        raise RuntimeError(f"{len(missing)} sampled comments not found in raw parquets")
    return out[["comment_id", "lab", "story_title", "comment"]]


def _make_manifest(rows: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Assign a stable row_id (shuffled display order) and a tune/test split."""
    rng_order = np.random.default_rng(seed + 1)
    rng_split = np.random.default_rng(seed + 2)
    order = rng_order.permutation(len(rows))
    shuffled = rows.iloc[order].reset_index(drop=True)
    shuffled.insert(0, "row_id", range(1, len(shuffled) + 1))
    split = np.array(["test"] * len(shuffled))
    tune_idx = rng_split.choice(len(shuffled), size=TUNE_N, replace=False)
    split[tune_idx] = "tune"
    shuffled["group"] = split
    return shuffled


def _write_sheet(path: pathlib.Path, rows: pd.DataFrame) -> None:
    """Write an xlsx with per-topic dropdowns. `group` is never written to the sheet."""
    wb = Workbook()
    ws = wb.active
    ws.title = "labels"
    ws.append(SHEET_COLUMNS)
    for _, r in rows.iterrows():
        ws.append([
            int(r["row_id"]), int(r["comment_id"]), r["lab"],
            r["story_title"] or "", r["comment"] or "",
            "", *["" for _ in TOPICS], "",
        ])
    n = len(rows)
    rel_col = SHEET_COLUMNS.index("relevant") + 1
    rel_letter = get_column_letter(rel_col)
    dv_rel = DataValidation(
        type="list", formula1=f'"{",".join(RELEVANT_CHOICES)}"', allow_blank=True,
    )
    ws.add_data_validation(dv_rel)
    dv_rel.add(f"{rel_letter}2:{rel_letter}{n + 1}")
    dv_topic = DataValidation(
        type="list", formula1=f'"{",".join(LABEL_CHOICES)}"', allow_blank=True,
    )
    ws.add_data_validation(dv_topic)
    for t in TOPICS:
        col = SHEET_COLUMNS.index(t) + 1
        letter = get_column_letter(col)
        dv_topic.add(f"{letter}2:{letter}{n + 1}")
    ws.freeze_panes = "A2"
    widths = {"row_id": 7, "comment_id": 11, "lab": 10, "story_title": 40, "comment": 80,
              "relevant": 10, "notes": 30}
    for i, name in enumerate(SHEET_COLUMNS, 1):
        ws.column_dimensions[get_column_letter(i)].width = widths.get(name, 14)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def build(*, raw_dir: pathlib.Path | None = None,
          out_path: pathlib.Path = FIRST_XLSX,
          manifest_path: pathlib.Path = MANIFEST_PATH) -> pathlib.Path:
    seed = _seed()
    rows = _draw_rows(raw_dir, seed)
    manifest = _make_manifest(rows, seed)
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest.to_csv(manifest_path, index=False)
    _write_sheet(out_path, manifest.drop(columns=["group"]))
    return out_path


def second(*, out_path: pathlib.Path = SECOND_XLSX,
           manifest_path: pathlib.Path = MANIFEST_PATH,
           stamp_path: pathlib.Path = STAMP_PATH,
           today: date | None = None,
           force: bool = False) -> pathlib.Path:
    today = today or date.today()
    if not force:
        if not stamp_path.exists():
            raise RuntimeError(
                f"no completion stamp at {stamp_path}: validate the filled first sheet first"
            )
        stamp_date = date.fromisoformat(stamp_path.read_text().strip())
        age = today - stamp_date
        if age < timedelta(days=SECOND_GATE_DAYS):
            raise RuntimeError(
                f"first sheet completed {age.days} days ago; need at least {SECOND_GATE_DAYS}"
            )
    manifest = pd.read_csv(manifest_path)
    seed = _seed()
    rng_pick = np.random.default_rng(seed + 3)
    rng_order = np.random.default_rng(seed + 4)
    pick_idx = rng_pick.choice(len(manifest), size=SECOND_N, replace=False)
    chosen = manifest.iloc[pick_idx].copy()
    order = rng_order.permutation(len(chosen))
    chosen = chosen.iloc[order].reset_index(drop=True)
    chosen["row_id"] = range(1, len(chosen) + 1)
    _write_sheet(out_path, chosen.drop(columns=["group"]))
    return out_path


def validate(path: pathlib.Path, *, manifest_path: pathlib.Path = MANIFEST_PATH,
             stamp_path: pathlib.Path = STAMP_PATH,
             today: date | None = None) -> list[str]:
    """Return a list of human-readable problems. If empty and sheet matches the
    first-sheet manifest row count, stamp today's date."""
    wb = load_workbook(path, data_only=True)
    ws = wb.active
    header = [c.value for c in ws[1]]
    missing_cols = [c for c in SHEET_COLUMNS if c not in header]
    problems: list[str] = []
    if missing_cols:
        return [f"missing columns: {missing_cols}"]
    idx = {name: header.index(name) for name in SHEET_COLUMNS}
    df_rows = list(ws.iter_rows(min_row=2, values_only=True))
    manifest = pd.read_csv(manifest_path)
    expected_pairs = set(zip(manifest["comment_id"].astype(int), manifest["lab"].astype(str)))
    seen_pairs: set[tuple[int, str]] = set()
    for row_i, row in enumerate(df_rows, start=2):
        if all(v is None or v == "" for v in row):
            continue
        cid, lab = row[idx["comment_id"]], row[idx["lab"]]
        rel = row[idx["relevant"]]
        notes = row[idx["notes"]]
        if cid is None or lab is None:
            problems.append(f"row {row_i}: missing comment_id or lab")
            continue
        pair = (int(cid), str(lab))
        if pair not in expected_pairs:
            problems.append(f"row {row_i}: unknown pair {pair}")
        if pair in seen_pairs:
            problems.append(f"row {row_i}: duplicate pair {pair}")
        seen_pairs.add(pair)
        if rel not in RELEVANT_CHOICES:
            problems.append(f"row {row_i}: relevant={rel!r} (must be yes/no)")
        for t in TOPICS:
            v = row[idx[t]]
            if v in (None, ""):
                continue
            if v not in LABEL_CHOICES:
                problems.append(f"row {row_i}: {t}={v!r} (must be positive/neutral/negative)")
            elif rel == "no":
                problems.append(f"row {row_i}: relevant=no but {t}={v!r} (clear topics or mark yes)")
        if notes is not None and notes != "" and not isinstance(notes, str):
            problems.append(f"row {row_i}: notes must be text")
    missing_pairs = expected_pairs - seen_pairs
    if missing_pairs:
        problems.append(f"{len(missing_pairs)} expected pairs not labelled (first: {sorted(missing_pairs)[:3]})")
    is_first_sheet = len(expected_pairs) == len(manifest) and len(seen_pairs) == len(manifest)
    if not problems and is_first_sheet:
        stamp_path.parent.mkdir(parents=True, exist_ok=True)
        stamp_path.write_text((today or date.today()).isoformat())
    return problems


def _cli() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("build")
    s = sub.add_parser("second")
    s.add_argument("--force", action="store_true", help="skip the 10-day gate")
    v = sub.add_parser("validate")
    v.add_argument("path")
    args = p.parse_args()
    if args.cmd == "build":
        path = build()
        print(f"Wrote {path} and {MANIFEST_PATH}")
    elif args.cmd == "second":
        path = second(force=args.force)
        print(f"Wrote {path}")
    elif args.cmd == "validate":
        problems = validate(pathlib.Path(args.path))
        if problems:
            print(f"{len(problems)} problems:")
            for msg in problems:
                print(f"  - {msg}")
            raise SystemExit(1)
        print(f"OK. Stamp: {STAMP_PATH} → {datetime.now().date().isoformat()}")


if __name__ == "__main__":
    _cli()
