"""Demo-only HTTP inference API for the large synthetic int8 CNN."""
from __future__ import annotations

import os
from pathlib import Path
from threading import Lock
from typing import Literal

import numpy as np
from ai_edge_litert.interpreter import Interpreter
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from config import BAND_ALL, FS, WIN
from features import bandpass

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = Path(os.environ.get(
    "MINE_AI_API_MODEL",
    ROOT / "models" / "synthetic_model2_cnn_int8.tflite",
))
META_PATH = Path(os.environ.get(
    "MINE_AI_API_META",
    ROOT / "models" / "synthetic_model2_meta.json",
))
DISCLAIMER = "SYNTHETIC DEMO ONLY. Not field validated. Not for safety decisions."


class PredictRequest(BaseModel):
    data_source: Literal["synthetic"] = "synthetic"
    sample_rate_hz: float
    # Each row is one sample: [ax, ay, az]. Values are generated arbitrary units.
    samples: list[list[float]] = Field(min_length=WIN, max_length=WIN)


def load_model():
    if not MODEL_PATH.is_file():
        raise FileNotFoundError(f"TFLite model not found: {MODEL_PATH}")
    if not META_PATH.is_file():
        raise FileNotFoundError(f"Model metadata not found: {META_PATH}")
    import json

    metadata = json.loads(META_PATH.read_text(encoding="utf-8"))
    if metadata.get("source") != "SYNTHETIC":
        raise ValueError("This endpoint is restricted to the synthetic demo model.")
    interpreter = Interpreter(model_path=str(MODEL_PATH))
    interpreter.allocate_tensors()
    input_details = interpreter.get_input_details()[0]
    output_details = interpreter.get_output_details()[0]
    input_scale, input_zero = input_details["quantization"]
    output_scale, output_zero = output_details["quantization"]
    if not input_scale or not output_scale:
        raise ValueError("The int8 model is missing quantization parameters.")
    return interpreter, input_details, output_details, metadata, (
        float(input_scale), int(input_zero), float(output_scale), int(output_zero)
    )


INTERPRETER, INPUT, OUTPUT, MODEL_META, QUANT = load_model()
FIELD_SCALE = np.asarray(MODEL_META["scale"], dtype=np.float32)
THRESHOLD = float(MODEL_META["threshold"])
INTERPRETER_LOCK = Lock()
app = FastAPI(title="Synthetic Rock Activity Model API", docs_url=None, redoc_url=None)
LATEST_LIVE_RESULT = None


@app.get("/health")
def health():
    return {"status": "ready", "model": MODEL_PATH.name, "source": "SYNTHETIC",
            "disclaimer": DISCLAIMER}


@app.get("/v1/live/latest")
def live_latest():
    if LATEST_LIVE_RESULT is None:
        return {"status": "WAITING", "score": None, "threshold": THRESHOLD,
                "piezo_raw": None, "piezo_reported_peak_frequency": None,
                "data_source": "SYNTHETIC", "disclaimer": DISCLAIMER}
    return LATEST_LIVE_RESULT


def predict_samples(samples, sample_rate_hz=FS):
    """Run the saved synthetic CNN on one in-memory accelerometer window."""
    if sample_rate_hz != FS:
        raise ValueError(f"sample_rate_hz must be {FS} for this demo model")
    values = np.asarray(samples, dtype=np.float32)
    if values.shape != (WIN, 3):
        raise ValueError(f"samples must have shape ({WIN}, 3)")
    if not np.isfinite(values).all():
        raise ValueError("samples must contain only finite numbers")

    prepared = bandpass(values - values.mean(axis=0), *BAND_ALL)
    prepared = (prepared / FIELD_SCALE).astype(np.float32)[None, ...]
    input_scale, input_zero, output_scale, output_zero = QUANT
    quantized = np.clip(np.round(prepared / input_scale + input_zero), -128, 127).astype(np.int8)
    # A TFLite/LiteRT Interpreter instance is mutable; serialize invocations.
    with INTERPRETER_LOCK:
        INTERPRETER.set_tensor(INPUT["index"], quantized)
        INTERPRETER.invoke()
        raw = int(INTERPRETER.get_tensor(OUTPUT["index"])[0, 0])
    probability = float((raw - output_zero) * output_scale)
    is_event_like = probability >= THRESHOLD
    return {
        "model": "large synthetic CNN int8",
        "score": probability,
        "threshold": THRESHOLD,
        "event_like": is_event_like,
        "status": "WATCH" if is_event_like else "NORMAL",
        "data_source": "SYNTHETIC",
        "disclaimer": DISCLAIMER,
    }


@app.post("/v1/demo/predict")
def predict(request: PredictRequest):
    try:
        return predict_samples(request.samples, request.sample_rate_hz)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
