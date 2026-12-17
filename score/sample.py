"""Sample (comment, lab) pairs for labelling, per SPEC §3.

For each (lab, week): keep one random comment per account, then draw at
most `sample_cap_per_lab_week` of them. Seeded by `settings.yaml`.
Idempotent.
"""

import pathlib

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
SETTINGS_YAML = REPO_ROOT / "config" / "settings.yaml"
RAW_DIR = REPO_ROOT / "data" / "raw" / "hackernews"
OUT_PATH = REPO_ROOT / "data" / "private" / "sampled_pairs.parquet"

SAMPLE_COLUMNS = ["comment_id", "lab", "week"]


def _settings() -> dict:
    with SETTINGS_YAML.open() as f:
        return yaml.safe_load(f)


def load_comments(raw_dir: pathlib.Path = RAW_DIR) -> pd.DataFrame:
    parts = [
        pd.read_parquet(fp)
        for fp in sorted(pathlib.Path(raw_dir).glob("comments_*.parquet"))
    ]
    if not parts:
        return pd.DataFrame(columns=["comment_id", "author_hash", "labs", "created_at_i"])
    return pd.concat(parts, ignore_index=True)


def build_sample(
    raw_dir: pathlib.Path = RAW_DIR, *, seed: int | None = None, cap: int | None = None
) -> pd.DataFrame:
    s = _settings()
    seed = int(s["seed"]) if seed is None else seed
    cap = int(s["sample_cap_per_lab_week"]) if cap is None else cap
    df = load_comments(raw_dir)
    if df.empty:
        return pd.DataFrame(columns=SAMPLE_COLUMNS)
    exploded = df.explode("labs").rename(columns={"labs": "lab"})
    exploded = exploded.dropna(subset=["lab"])
    exploded["week"] = (
        pd.to_datetime(exploded["created_at_i"].astype(int), unit="s")
        .dt.to_period("W")
        .dt.start_time.dt.date
    )
    rng = np.random.default_rng(seed)
    exploded = exploded.sort_values(["lab", "week", "comment_id"]).reset_index(drop=True)
    exploded["_r"] = rng.random(len(exploded))
    one_per_acct = exploded.sort_values(
        ["lab", "week", "author_hash", "_r"]
    ).drop_duplicates(subset=["lab", "week", "author_hash"], keep="first")
    ranked = one_per_acct.sort_values(["lab", "week", "_r"]).reset_index(drop=True)
    ranked["_rank"] = ranked.groupby(["lab", "week"]).cumcount()
    picked = ranked[ranked["_rank"] < cap][SAMPLE_COLUMNS]
    return picked.sort_values(["lab", "week", "comment_id"]).reset_index(drop=True)


def main() -> None:
    df = build_sample()
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT_PATH, index=False)
    print(f"Wrote {OUT_PATH} ({len(df)} rows)")


if __name__ == "__main__":
    main()
