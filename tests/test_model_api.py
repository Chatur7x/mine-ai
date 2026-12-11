"""Local route and preprocessing checks for the synthetic-only inference API."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from ai_edge_litert.interpreter import Interpreter
from fastapi.testclient import TestClient

from api import app as api_module
from config import BAND_ALL
from dataset import _read_input_csv
from features import bandpass

CLIENT = TestClient(api_module.app)


def test_health_route_identifies_synthetic_model():
    response = CLIENT.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready"
    assert body["source"] == "SYNTHETIC"
    assert "Not field validated" in body["disclaimer"]


def test_prediction_matches_the_saved_int8_inference_path():
    source = _read_input_csv(Path("data/synthetic/raw/s09.csv"))
    samples = source.loc[3000:3999, ["ax", "ay", "az"]].to_numpy(dtype=np.float32)
    response = CLIENT.post("/v1/demo/predict", json={
        "data_source": "synthetic", "sample_rate_hz": 1000,
        "samples": samples.tolist(),
    })
    assert response.status_code == 200, response.text
    body = response.json()
    expected_input = bandpass(samples - samples.mean(axis=0), *BAND_ALL)
    expected_input /= np.asarray(api_module.MODEL_META["scale"], dtype=np.float32)
    interpreter = Interpreter(model_path=str(api_module.MODEL_PATH))
    interpreter.allocate_tensors()
    input_detail = interpreter.get_input_details()[0]
    output_detail = interpreter.get_output_details()[0]
    input_scale, input_zero = input_detail["quantization"]
    output_scale, output_zero = output_detail["quantization"]
    quantized = np.clip(np.round(expected_input[None] / input_scale + input_zero), -128, 127).astype(np.int8)
    interpreter.set_tensor(input_detail["index"], quantized)
    interpreter.invoke()
    raw = int(interpreter.get_tensor(output_detail["index"])[0, 0])
    expected = (raw - output_zero) * output_scale
    assert body["score"] == pytest.approx(float(expected), abs=1e-7)
    assert body["threshold"] == api_module.THRESHOLD
    assert body["event_like"] is (body["score"] >= body["threshold"])
    assert body["data_source"] == "SYNTHETIC"


def test_prediction_rejects_bad_rate_shape_and_non_synthetic_source():
    source = _read_input_csv(Path("data/synthetic/raw/s09.csv"))
    samples = source.loc[:999, ["ax", "ay", "az"]].to_numpy(dtype=float).tolist()
    base = {"data_source": "synthetic", "sample_rate_hz": 1000, "samples": samples}
    assert CLIENT.post("/v1/demo/predict", json={**base, "sample_rate_hz": 500}).status_code == 422
    assert CLIENT.post("/v1/demo/predict", json={**base, "samples": samples[:-1]}).status_code == 422
    assert CLIENT.post("/v1/demo/predict", json={**base, "data_source": "real"}).status_code == 422
