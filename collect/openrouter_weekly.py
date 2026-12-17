"""Build the weekly lab-share table from saved OpenRouter raw rankings.

Reads every `rankings_*.json` in `data/raw/openrouter/` (skipping the
`_ctx` files, which Phase 9's prompt-size test reads directly). Maps
slug prefixes to lab IDs from `config/labs.yaml`; unknown prefixes roll
up under `unmapped`; the aggregator's own `other` row stays as `other`.

Rules from SPEC section 2:
- Weeks start Monday, UTC. Incomplete weeks (fewer than 7 distinct days)
  are dropped.
- A lab with no model in the top 50 for a whole week is missing (NaN),
  not zero.
- Shares include the `other` row in the denominator; `share_paid_only`
  excludes `:free` models from both numerator and denominator.
"""

import json
import pathlib
from datetime import date, timedelta

import pandas as pd
import yaml

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
LABS_YAML = REPO_ROOT / "config" / "labs.yaml"
DEFAULT_RAW = REPO_ROOT / "data" / "raw" / "openrouter"
DEFAULT_OUT = REPO_ROOT / "data" / "private" / "openrouter_weekly.parquet"

WEEKLY_COLUMNS = [
    "week", "entity", "entity_kind", "tokens", "tokens_paid",
    "share", "share_paid_only",
]


def _prefixes() -> dict[str, str]:
    with LABS_YAML.open() as f:
        data = yaml.safe_load(f)
    return {info["openrouter_prefix"]: lab_id for lab_id, info in data["labs"].items()}


def _classify(model_slug: str, prefixes: dict[str, str]) -> tuple[str, str]:
    if model_slug == "other":
        return "other", "other"
    for prefix, lab_id in prefixes.items():
        if model_slug.startswith(prefix):
            return "lab", lab_id
    return "unmapped", "unmapped"


def _monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def build_weekly(raw_dir: pathlib.Path = DEFAULT_RAW) -> pd.DataFrame:
    prefixes = _prefixes()
    raw_rows: list[dict] = []
    for fp in sorted(pathlib.Path(raw_dir).glob("rankings_*.json")):
        if "_ctx" in fp.name:
            continue
        payload = json.loads(fp.read_text())
        for r in payload.get("data", []):
            raw_rows.append({
                "date": date.fromisoformat(r["date"]),
                "model": r["model_permaslug"],
                "tokens": int(r["total_tokens"]),
            })
    if not raw_rows:
        return pd.DataFrame(columns=WEEKLY_COLUMNS)

    df = pd.DataFrame(raw_rows)
    df["week"] = df["date"].map(_monday)
    df["is_free"] = df["model"].str.endswith(":free")

    days_per_week = df.groupby("week")["date"].nunique()
    full_weeks = days_per_week[days_per_week == 7].index
    df = df[df["week"].isin(full_weeks)].copy()
    if df.empty:
        return pd.DataFrame(columns=WEEKLY_COLUMNS)

    classified = [_classify(m, prefixes) for m in df["model"]]
    df["entity_kind"] = [k for k, _ in classified]
    df["entity"] = [e for _, e in classified]
    df["tokens_paid"] = df["tokens"].where(~df["is_free"], 0)

    g = df.groupby(["week", "entity", "entity_kind"], as_index=False).agg(
        tokens=("tokens", "sum"),
        tokens_paid=("tokens_paid", "sum"),
    )
    tot = g.groupby("week", as_index=False).agg(
        total=("tokens", "sum"),
        total_paid=("tokens_paid", "sum"),
    )
    g = g.merge(tot, on="week")
    g["share"] = g["tokens"] / g["total"]
    g["share_paid_only"] = g["tokens_paid"] / g["total_paid"]
    g = g.drop(columns=["total", "total_paid"])

    missing_rows: list[dict] = []
    present = set(zip(g["week"], g["entity"], strict=False))
    for w in sorted(g["week"].unique()):
        for lab in prefixes.values():
            if (w, lab) not in present:
                missing_rows.append({
                    "week": w, "entity": lab, "entity_kind": "lab",
                    "tokens": None, "tokens_paid": None,
                    "share": None, "share_paid_only": None,
                })
    if missing_rows:
        g = pd.concat([g, pd.DataFrame(missing_rows)], ignore_index=True)

    g = g[WEEKLY_COLUMNS].sort_values(["week", "entity"]).reset_index(drop=True)
    return g


def main() -> None:
    out = build_weekly()
    DEFAULT_OUT.parent.mkdir(parents=True, exist_ok=True)
    out.to_parquet(DEFAULT_OUT, index=False)
    print(f"Wrote {DEFAULT_OUT} ({len(out)} rows)")


if __name__ == "__main__":
    main()
