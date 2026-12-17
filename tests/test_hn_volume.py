import json
from datetime import date
from pathlib import Path

import httpx
import pandas as pd
import respx

from collect import hn_volume

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "hn_algolia_count.json").read_text()
)


@respx.mock
def test_fetch_nbhits_builds_correct_request():
    route = respx.get(hn_volume.ALGOLIA_URL).mock(
        return_value=httpx.Response(200, json=FIXTURE)
    )
    nb = hn_volume.fetch_nbhits("Claude", date(2025, 1, 1), date(2025, 2, 1))
    assert nb == 42
    params = route.calls[0].request.url.params
    assert params["query"] == "Claude"
    assert params["tags"] == "comment"
    assert params["typoTolerance"] == "false"
    assert "created_at_i>=" in params["numericFilters"]
    assert "created_at_i<" in params["numericFilters"]


def test_pivot_by_lab_sums_aliases():
    df = pd.DataFrame([
        {"month": date(2025, 1, 1), "lab": "openai", "alias": "OpenAI", "nbHits": 10},
        {"month": date(2025, 1, 1), "lab": "openai", "alias": "ChatGPT", "nbHits": 20},
        {"month": date(2025, 1, 1), "lab": "anthropic", "alias": "Claude", "nbHits": 5},
        {"month": date(2025, 2, 1), "lab": "openai", "alias": "OpenAI", "nbHits": 7},
    ])
    out = hn_volume.pivot_by_lab(df)
    assert out.loc[date(2025, 1, 1), "openai"] == 30
    assert out.loc[date(2025, 1, 1), "anthropic"] == 5
    assert out.loc[date(2025, 2, 1), "openai"] == 7


def test_aliases_come_from_labs_yaml():
    pairs = hn_volume._aliases()
    labs = {lab for lab, _ in pairs}
    assert labs == {"openai", "anthropic", "google", "deepseek", "xai"}
    assert ("anthropic", "Claude") in pairs
    assert ("xai", "Grok") in pairs
