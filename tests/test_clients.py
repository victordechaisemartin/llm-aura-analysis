import json
from datetime import date

import httpx
import pytest
import respx

from collect import capability, openrouter, ramp


@respx.mock
def test_openrouter_fetch_window(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test")
    respx.get(openrouter.BASE_URL).mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    out = openrouter.fetch_window(date(2025, 1, 1), date(2025, 12, 31), out_dir=tmp_path)
    assert out.exists()
    payload = json.loads(out.read_text())
    assert payload["data"] == []
    assert "_as_of" in payload
    req = respx.calls[0].request
    assert req.headers["Authorization"] == "Bearer sk-test"
    assert req.url.params["start_date"] == "2025-01-01"
    assert req.url.params["end_date"] == "2025-12-31"
    openrouter.fetch_window(date(2025, 1, 1), date(2025, 12, 31), out_dir=tmp_path)
    assert len(respx.calls) == 1


@respx.mock
def test_openrouter_fetch_window_context_bucket(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test")
    respx.get(openrouter.BASE_URL).mock(
        return_value=httpx.Response(200, json={"data": []})
    )
    out = openrouter.fetch_window(
        date(2025, 1, 1), date(2025, 12, 31),
        context_bucket=True, out_dir=tmp_path,
    )
    assert "_ctx" in out.name
    assert respx.calls[0].request.url.params["dimensions"] == "context_bucket"


@respx.mock
def test_ramp_fetch_series(tmp_path, monkeypatch):
    monkeypatch.setenv("FRED_API_KEY", "fred-test")
    respx.get(ramp.FRED_URL).mock(
        return_value=httpx.Response(
            200, json={"observations": [{"date": "2025-01-01", "value": "0.1"}]}
        )
    )
    out = ramp.fetch_series("RAMPAIOPENAI", out_dir=tmp_path)
    assert out.exists()
    req = respx.calls[0].request
    assert req.url.params["series_id"] == "RAMPAIOPENAI"
    assert req.url.params["api_key"] == "fred-test"
    assert req.url.params["file_type"] == "json"


def test_ramp_build_monthly_skips_missing_values(tmp_path):
    (tmp_path / "fred_RAMPAIOPENAI.json").write_text(
        json.dumps({"observations": [
            {"date": "2025-01-01", "value": "0.023"},
            {"date": "2025-02-01", "value": "0.025"},
            {"date": "2025-03-01", "value": "."},
        ]})
    )
    df = ramp.build_monthly(raw_dir=tmp_path)
    assert len(df) == 2
    assert set(df["lab"]) == {"openai"}
    assert df.iloc[0]["value"] == pytest.approx(0.023)


@respx.mock
def test_capability_save_snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("ARTIFICIAL_ANALYSIS_API_KEY", "aa-test")
    respx.get(capability.AA_URL).mock(
        return_value=httpx.Response(200, json={"tier": "free", "data": []})
    )
    out = capability.save_snapshot(out_dir=tmp_path)
    assert out.exists()
    req = respx.calls[0].request
    assert req.headers["x-api-key"] == "aa-test"
    capability.save_snapshot(out_dir=tmp_path)
    assert len(respx.calls) == 1
