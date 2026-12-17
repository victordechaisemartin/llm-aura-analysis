"""Per-(lab, month) counts of comments, accounts, and sampled pairs."""

import pathlib
from datetime import date

import pandas as pd

from score.sample import RAW_DIR, build_sample, load_comments


def summary(raw_dir: pathlib.Path = RAW_DIR, sample: pd.DataFrame | None = None) -> pd.DataFrame:
    df = load_comments(raw_dir)
    if df.empty:
        return pd.DataFrame(columns=["lab", "month", "comments", "accounts", "sampled_pairs"])
    exploded = df.explode("labs").rename(columns={"labs": "lab"}).dropna(subset=["lab"])
    exploded["month"] = (
        pd.to_datetime(exploded["created_at_i"].astype(int), unit="s")
        .dt.to_period("M").dt.start_time.dt.date
    )
    comments = exploded.groupby(["lab", "month"])["comment_id"].nunique().rename("comments")
    accounts = exploded.groupby(["lab", "month"])["author_hash"].nunique().rename("accounts")
    if sample is None:
        sample = build_sample(raw_dir)
    sample = sample.copy()
    sample["month"] = sample["week"].map(lambda w: date(w.year, w.month, 1))
    pairs = sample.groupby(["lab", "month"]).size().rename("sampled_pairs")
    out = pd.concat([comments, accounts, pairs], axis=1).fillna(0).astype(int).reset_index()
    return out.sort_values(["lab", "month"]).reset_index(drop=True)


def main() -> None:
    print(summary().to_string(index=False))


if __name__ == "__main__":
    main()
