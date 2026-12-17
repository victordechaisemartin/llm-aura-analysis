"""One-page summary of the weekly OpenRouter table."""

import pandas as pd

from collect.openrouter_weekly import DEFAULT_OUT, build_weekly


def summary(df: pd.DataFrame) -> str:
    if df.empty:
        return "No complete weeks of OpenRouter rankings found."
    weeks = sorted(df["week"].unique())
    lines = [f"Weeks covered: {len(weeks)} ({weeks[0]} to {weeks[-1]})"]
    labs_df = df[df["entity_kind"] == "lab"]
    lines.append("Missing weeks per lab:")
    for lab in sorted(labs_df["entity"].unique()):
        missing = int(labs_df.loc[labs_df["entity"] == lab, "tokens"].isna().sum())
        lines.append(f"  {lab}: {missing}")
    total = df["tokens"].sum()
    unmapped = df.loc[df["entity"] == "unmapped", "tokens"].sum()
    pct = (100 * unmapped / total) if total else 0
    lines.append(f"Unmapped share: {pct:.2f}%")
    return "\n".join(lines)


def main() -> None:
    df = pd.read_parquet(DEFAULT_OUT) if DEFAULT_OUT.exists() else build_weekly()
    print(summary(df))


if __name__ == "__main__":
    main()
