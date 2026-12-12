"""Checks for the numeric ESP32 serial format and the live status endpoint."""
import json
from urllib.error import URLError

import numpy as np
import pytest
from fastapi.testclient import TestClient

import live_esp32
from api import app as api_module
from live_esp32 import build_supabase_payload, downsample_waveform, load_env_file, parse_line, post_to_supabase
from train_multimodal import combined_features


def test_parse_esp32_printf_fields_in_order():
    row = parse_line(b"1.0,2.0,3.0,4.0,5.0,6.0,7.0,8.0,9.0,10.0,11.0,12.0,13,14.0\r\n")
    assert row.shape == (14,)
    np.testing.assert_array_equal(row[3:6], [4.0, 5.0, 6.0])
    assert row[12] == 13.0
    assert row[13] == 14.0


def test_parse_esp32_rejects_debug_and_nonfinite_rows():
    assert parse_line(b"ESP32 boot complete\r\n") is None
    assert parse_line(b"1,2,nan,4,5,6,7,8,9,10,11,12,13,14") is None
    assert parse_line(b"1,2,3") is None


def test_parse_esp32_allows_nan_only_for_unused_peak_frequency():
    row = parse_line(b"1,2,3,4,5,6,7,8,9,10,11,12,13,nan\n")
    assert row is not None
    assert np.isnan(row[13])


def test_build_supabase_payload_maps_to_existing_table_columns():
    # Row fields: pitch,roll,yaw,linAx,linAy,linAz,ax,ay,az,gx,gy,gz,piezoVal,latestPeakFreq
    row = parse_line(b"1,2,3,4,5,6,7,8,9,10,11,12,13,14")
    payload = build_supabase_payload(row)
    # linAx/linAy/linAz -> ax/ay/az (not the raw ax/ay/az columns 7-9), piezoVal -> piezo.
    assert payload == {"pitch": 1.0, "roll": 2.0, "yaw": 3.0,
                       "ax": 4.0, "ay": 5.0, "az": 6.0, "piezo": 13.0,
                       "status": 1}
    assert build_supabase_payload(row, status=3)["status"] == 3
    with pytest.raises(ValueError):
        build_supabase_payload(row, status=9)
    json.dumps(payload)  # must be JSON-serializable for the REST POST


def test_load_env_file_sets_missing_vars_without_overriding(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\nSUPABASE_URL=https://example.supabase.co\nSUPABASE_ANON_KEY='anon-key'\n")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_ANON_KEY", raising=False)
    load_env_file(env_file)
    import os
    assert os.environ["SUPABASE_URL"] == "https://example.supabase.co"
    assert os.environ["SUPABASE_ANON_KEY"] == "anon-key"
    monkeypatch.setenv("SUPABASE_URL", "https://real-env.example.co")
    load_env_file(env_file)
    assert os.environ["SUPABASE_URL"] == "https://real-env.example.co"


def test_post_to_supabase_posts_json_with_auth_headers(monkeypatch):
    captured = {}

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return b""

    def fake_urlopen(request, timeout=None):
        captured["url"] = request.full_url
        captured["method"] = request.get_method()
        captured["data"] = json.loads(request.data.decode("utf-8"))
        captured["apikey"] = request.get_header("Apikey")
        captured["auth"] = request.get_header("Authorization")
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(live_esp32.urlrequest, "urlopen", fake_urlopen)
    assert post_to_supabase({"pitch": 1.0}, url="https://example.supabase.co/", key="anon-key") is True
    assert captured["url"] == "https://example.supabase.co/rest/v1/sensor_readings"
    assert captured["method"] == "POST" and captured["data"] == {"pitch": 1.0}
    assert captured["apikey"] == "anon-key" and captured["auth"] == "Bearer anon-key"


def test_post_to_supabase_failure_returns_false_instead_of_raising(monkeypatch):
    def failing_urlopen(request, timeout=None):
        raise URLError("no network")

    monkeypatch.setattr(live_esp32.urlrequest, "urlopen", failing_urlopen)
    assert post_to_supabase({"pitch": 1.0}, url="https://example.supabase.co", key="anon-key") is False


def test_multimodal_feature_vector_contains_accel_and_piezo_features():
    t = np.arange(1000) / 1000
    acceleration = np.column_stack([np.sin(2 * np.pi * 30 * t),
                                    np.sin(2 * np.pi * 40 * t),
                                    np.sin(2 * np.pi * 50 * t)])
    piezo = np.sin(2 * np.pi * 145 * t)
    vector = combined_features(acceleration, piezo)
    assert vector.shape == (25,)
    assert np.isfinite(vector).all()


def test_downsample_waveform_caps_points_and_keeps_axes():
    rows = np.column_stack([np.arange(1000), np.arange(1000) * 2, -np.arange(1000)])
    waveform = downsample_waveform(rows)
    assert len(waveform["ax"]) == 120
    assert len(waveform["ay"]) == 120
    assert waveform["ax"][0] == 0 and waveform["ax"][-1] == 999
    assert waveform["az"][-1] == -999
    assert downsample_waveform([]) == {"ax": [], "ay": [], "az": []}


def test_live_endpoint_reports_waiting_then_latest_result(monkeypatch):
    client = TestClient(api_module.app)
    monkeypatch.setattr(api_module, "LATEST_LIVE_RESULT", None)
    waiting = client.get("/v1/live/latest").json()
    assert waiting["status"] == "WAITING"
    result = {"status": "WATCH", "score": 0.8, "data_source": "SYNTHETIC"}
    monkeypatch.setattr(api_module, "LATEST_LIVE_RESULT", result)
    assert client.get("/v1/live/latest").json() == result
