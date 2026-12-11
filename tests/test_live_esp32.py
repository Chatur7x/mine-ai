"""Checks for the numeric ESP32 serial format and the live status endpoint."""
import numpy as np
from fastapi.testclient import TestClient

from api import app as api_module
from live_esp32 import parse_line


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


def test_live_endpoint_reports_waiting_then_latest_result(monkeypatch):
    client = TestClient(api_module.app)
    monkeypatch.setattr(api_module, "LATEST_LIVE_RESULT", None)
    waiting = client.get("/v1/live/latest").json()
    assert waiting["status"] == "WAITING"
    result = {"status": "WATCH", "score": 0.8, "data_source": "SYNTHETIC"}
    monkeypatch.setattr(api_module, "LATEST_LIVE_RESULT", result)
    assert client.get("/v1/live/latest").json() == result
