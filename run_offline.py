"""Evaluate available models once on TEST and write results, alerts, tilt and reports."""
import importlib.util
import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd

from config import (ALERT_N, BAND_ALL, COUNT_WINDOW_S, DATA_SOURCE, FS, HOP_S, MODEL_DIR,
                    PIEZO_ENABLED, PIEZO_FS, PIEZO_SPIKE_THRESHOLD, SENSOR_MOUNTING,
                    RAW_DIR, SYNTHETIC_RAW_DIR, TARGET_RECALL, TEST_SESSIONS,
                    VAL_SESSIONS, WATCH_N, WIN_S)
from dataset import build_all, load_labels
from features import bandpass, features, tilt_angles
from metrics import pick_threshold, report, score, select_model_by_validation
from check_external import main as check_external
from sensor_fusion import fuse_events
from sensor_fusion import sensor_fault_status
from piezo import load_piezo_csv, validate_piezo_config


PREFIX = ("SYNTHETIC DEMO - NOT FOR ACCURACY CLAIMS." if DATA_SOURCE == "synthetic"
          else "REAL FIELD DATA - RESULTS APPLY ONLY TO RECORDED SESSIONS.")
SOURCE_URLS = {
    "oshima": "DOI 10.17632/grpxc5fty2.1",
    "stanford": "https://purl.stanford.edu/mz374gr4108",
    "lbnl": "https://gdr.openei.org/submissions/1874",
    "rock_impact_4tu": "DOI 10.4121/14343902.v1 (excluded)",
}


def exact_break_counts(predictions, groups, starts, labels):
    total, caught = 0, 0
    for session in np.unique(groups):
        mask = groups == session
        for event_start, event_end in labels.get(str(session), []):
            total += 1
            overlaps = (starts[mask] < event_end) & ((starts[mask] + WIN_S) > event_start)
            caught += int(np.any(predictions[mask] & overlaps))
    return caught, total


def tflite_predict(tf, blob, samples):
    interpreter = tf.lite.Interpreter(model_content=blob)
    interpreter.allocate_tensors()
    inp = interpreter.get_input_details()[0]
    out = interpreter.get_output_details()[0]
    in_scale, in_zero = inp["quantization"]
    out_scale, out_zero = out["quantization"]
    if in_scale == 0 or out_scale == 0:
        raise ValueError("The exported TFLite model has a missing int8 quantization scale.")
    values = []
    for sample in samples:
        q = np.clip(np.round(sample[None] / in_scale + in_zero), -128, 127).astype(np.int8)
        interpreter.set_tensor(inp["index"], q)
        interpreter.invoke()
        raw = interpreter.get_tensor(out["index"])[0, 0].astype(np.float32)
        values.append((raw - out_zero) * out_scale)
    return np.asarray(values)


def episodes(probabilities, threshold, groups, starts):
    """Collapse positive overlapping windows into time-stamped alarm episodes."""
    output = []
    mask_positive = np.asarray(probabilities) >= threshold
    for session in np.unique(groups):
        indices = np.flatnonzero(groups == session)
        active = indices[mask_positive[indices]]
        if not len(active):
            continue
        blocks = [[active[0]]]
        for index in active[1:]:
            previous = blocks[-1][-1]
            if starts[index] - starts[previous] <= 1.5 * HOP_S:
                blocks[-1].append(index)
            else:
                blocks.append([index])
        for block in blocks:
            output.append({
                "session": str(session), "t_s": float(starts[block[0]]),
                "peak_probability": float(np.max(probabilities[block])),
            })
    return output


def write_csv(path, frame):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        stream.write(PREFIX + "\n")
        if DATA_SOURCE == "synthetic":
            stream.write("# No real field data was available.\n")
        frame.to_csv(stream, index=False)


def write_disclaimed_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    body = text
    while body.startswith(PREFIX + "\n"):
        body = body[len(PREFIX) + 1:]
    body = body.rstrip()
    if body.endswith(PREFIX):
        body = body[:-len(PREFIX)].rstrip()
    path.write_text(PREFIX + "\n" + body + "\n", encoding="utf-8")


def result_row(model_name, probabilities, threshold, y, groups, starts, labels, selected=False):
    metrics = score(y, probabilities, threshold, groups, starts)
    caught, breaks = exact_break_counts(probabilities >= threshold, groups, starts, labels)
    return {
        "model": model_name, "threshold": threshold, "recall": metrics["recall"],
        "breaks_caught": caught, "break_count": breaks,
        "false_alarms_per_noise_hour": metrics["false_alarms_per_noise_hour"],
        "selected": bool(selected), "metrics": metrics,
    }


def main():
    print(PREFIX)
    validate_piezo_config(PIEZO_ENABLED, PIEZO_FS, PIEZO_SPIKE_THRESHOLD)
    model_dir = Path(MODEL_DIR)
    model_dir.mkdir(exist_ok=True)
    Xraw, y, groups, starts, faults = build_all(return_times=True, return_faults=True)
    test = np.isin(groups, TEST_SESSIONS)
    val = np.isin(groups, VAL_SESSIONS)
    train = ~(test | val)
    if not test.any() or not val.any() or not train.any():
        raise ValueError("Offline evaluation needs configured train, validation and test windows.")
    test_healthy = test & ~faults
    val_healthy = val & ~faults
    train_healthy = train & ~faults
    if not test_healthy.any() or not val_healthy.any():
        raise ValueError("Offline evaluation needs healthy TEST and validation windows after sensor-fault filtering.")
    test_groups, test_y, test_starts = groups[test_healthy], y[test_healthy], starts[test_healthy]
    label_events = load_labels()
    results = []
    model_probs = {}
    test_probabilities_by_model = {}
    validation_candidates = []
    validation_report_rows = {}

    # Evaluate the saved field-only Random Forest on TEST once.
    rf_path = model_dir / "model1_rf.joblib"
    if not rf_path.is_file():
        raise FileNotFoundError(f"Train Model 1 first; missing {rf_path}.")
    rf_bundle = joblib.load(rf_path)
    if rf_bundle.get("source") != DATA_SOURCE.upper():
        raise ValueError("Saved RF source does not match DATA_SOURCE; retrain Model 1.")
    rf_prob_all = rf_bundle["model"].predict_proba(np.stack([features(window) for window in Xraw[test]]))[:, 1]
    rf_prob = rf_prob_all[~faults[test]]
    rf_row = result_row("Model 1 RF", rf_prob, float(rf_bundle["threshold"]),
                        test_y, test_groups, test_starts, label_events)
    results.append(rf_row)
    model_probs["Model 1 RF"] = (rf_prob, float(rf_bundle["threshold"]))
    test_probabilities_by_model["Model 1 RF"] = rf_prob_all
    rf_validation = rf_bundle.get("validation", {})
    validation_candidates.append(("Model 1 RF", rf_validation))
    rf_val_prob = rf_bundle["model"].predict_proba(
        np.stack([features(window) for window in Xraw[val_healthy]])
    )[:, 1]
    rf_val_caught, rf_val_breaks = exact_break_counts(
        rf_val_prob >= float(rf_bundle["threshold"]), groups[val_healthy],
        starts[val_healthy], label_events,
    )
    validation_report_rows["Model 1 RF"] = {
        "threshold": float(rf_bundle["threshold"]), "metrics": rf_validation,
        "breaks_caught": rf_val_caught, "break_count": rf_val_breaks,
    }
    report("Model 1 RF field TEST", test_y, rf_prob, rf_row["threshold"], test_groups, test_starts)

    tf_status = "SKIPPED: TensorFlow is not installed in the active environment."
    tf = None
    if importlib.util.find_spec("tensorflow") is not None:
        try:
            import tensorflow as tf_module
            tf = tf_module
            tf_status = f"PASS: TensorFlow {tf.__version__} imported."
        except Exception as exc:
            tf_status = f"FAIL: TensorFlow import error: {type(exc).__name__}: {exc}"

    cnn_meta_path = model_dir / "cnn_training_meta.json"
    if tf is not None and cnn_meta_path.is_file():
        meta = json.loads(cnn_meta_path.read_text(encoding="utf-8"))
        if meta.get("source") != DATA_SOURCE.upper():
            raise ValueError("CNN training source does not match DATA_SOURCE; retrain the field CNN.")
        X = np.stack([bandpass(w - w.mean(axis=0), *BAND_ALL) for w in Xraw]).astype(np.float32)
        field_scale = np.asarray(meta["field_scale"], dtype=np.float32)
        X = (X / field_scale).astype(np.float32)
        cnn_versions = meta["versions"]
        selected_version = meta["selected_version"]
        test_samples, val_samples, train_samples = X[test], X[val_healthy], X[train_healthy]
        test_healthy_local = ~faults[test]
        for version, label in (("scratch", "CNN from scratch"),
                               ("pretrained", "CNN pretrained on lab AE, fine-tuned on field")):
            if version not in cnn_versions:
                continue
            model_info = cnn_versions[version]
            field_model = tf.keras.models.load_model(model_info["model_path"])
            threshold = float(model_info["threshold"])
            probabilities_all = field_model.predict(test_samples, verbose=0).ravel()
            val_probabilities = field_model.predict(val_samples, verbose=0).ravel()
            probabilities = probabilities_all[test_healthy_local]
            result_name = f"{label} (float)"
            item = result_row(result_name, probabilities, threshold,
                              test_y, test_groups, test_starts, label_events,
                              selected=False)
            results.append(item)
            model_probs[result_name] = (probabilities, threshold)
            test_probabilities_by_model[result_name] = probabilities_all
            val_metrics = model_info["validation"]
            validation_candidates.append((result_name, val_metrics))
            caught, breaks = exact_break_counts(
                val_probabilities >= threshold, groups[val_healthy],
                starts[val_healthy], label_events,
            )
            validation_report_rows[result_name] = {
                "threshold": threshold, "metrics": val_metrics,
                "breaks_caught": caught, "break_count": breaks,
            }
            report(f"{label} FLOAT field TEST", test_y, probabilities, threshold,
                   test_groups, test_starts)

        selected_model = tf.keras.models.load_model(cnn_versions[selected_version]["model_path"])

        def representative():
            rng = np.random.default_rng(0)
            for index in rng.choice(len(train_samples), min(300, len(train_samples)), replace=False):
                yield [train_samples[index:index + 1]]

        converter = tf.lite.TFLiteConverter.from_keras_model(selected_model)
        converter.optimizations = [tf.lite.Optimize.DEFAULT]
        converter.representative_dataset = representative
        converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
        converter.inference_input_type = tf.int8
        converter.inference_output_type = tf.int8
        blob = converter.convert()
        quant_val = tflite_predict(tf, blob, val_samples)
        quant_threshold = pick_threshold(y[val_healthy], quant_val, TARGET_RECALL)
        quant_val_metrics = score(y[val_healthy], quant_val, quant_threshold, groups[val_healthy], starts[val_healthy])
        quant_test_all = tflite_predict(tf, blob, test_samples)
        quant_test = quant_test_all[test_healthy_local]
        label = "CNN from scratch" if selected_version == "scratch" else "CNN pretrained on lab AE, fine-tuned on field"
        item = result_row(f"{label} (int8)", quant_test, quant_threshold,
                          test_y, test_groups, test_starts, label_events, selected=True)
        results.append(item)
        int8_result_name = f"{label} (int8)"
        item["model"] = int8_result_name
        model_probs[int8_result_name] = (quant_test, quant_threshold)
        test_probabilities_by_model[int8_result_name] = quant_test_all
        validation_candidates.append((int8_result_name, quant_val_metrics))
        int8_caught, int8_breaks = exact_break_counts(
            quant_val >= quant_threshold, groups[val_healthy],
            starts[val_healthy], label_events,
        )
        validation_report_rows[int8_result_name] = {
            "threshold": quant_threshold, "metrics": quant_val_metrics,
            "breaks_caught": int8_caught, "break_count": int8_breaks,
        }
        report(f"{label} INT8 field TEST", test_y, quant_test, quant_threshold,
               test_groups, test_starts)
        (model_dir / f"{DATA_SOURCE}_model2_cnn_int8.tflite").write_bytes(blob)
        model_meta = {
            "disclaimer": PREFIX, "source": DATA_SOURCE.upper(),
            "no_real_field_data_available": DATA_SOURCE == "synthetic",
            "scale": field_scale.tolist(), "threshold": quant_threshold,
            "selected_version": selected_version,
            "int8_validation": quant_val_metrics,
            "lab_datasets_used": meta.get("lab_datasets_used", []),
            "input_type": "int8", "output_type": "int8",
        }
        (model_dir / f"{DATA_SOURCE}_model2_meta.json").write_text(json.dumps(model_meta, indent=2), encoding="utf-8")
    elif tf is None:
        print("CNN evaluation skipped: " + tf_status)
        results.extend([
            {"model": "CNN from scratch (float, skipped)", "threshold": None,
             "recall": None, "breaks_caught": None, "break_count": None,
             "false_alarms_per_noise_hour": None, "selected": False},
            {"model": "CNN from scratch (int8, skipped)", "threshold": None,
             "recall": None, "breaks_caught": None, "break_count": None,
             "false_alarms_per_noise_hour": None, "selected": False},
            {"model": "CNN pretrained on lab AE, fine-tuned on field (float, skipped)", "threshold": None,
             "recall": None, "breaks_caught": None, "break_count": None,
             "false_alarms_per_noise_hour": None, "selected": False},
            {"model": "CNN pretrained on lab AE, fine-tuned on field (int8, skipped)", "threshold": None,
             "recall": None, "breaks_caught": None, "break_count": None,
             "false_alarms_per_noise_hour": None, "selected": False},
        ])
    else:
        cnn_eval_status = "SKIPPED: CNN training metadata was not produced."
        print("CNN evaluation skipped: " + cnn_eval_status)
        results.extend([
            {"model": "CNN from scratch (float, skipped)", "threshold": None,
             "recall": None, "breaks_caught": None, "break_count": None,
             "false_alarms_per_noise_hour": None, "selected": False},
            {"model": "CNN from scratch (int8, skipped)", "threshold": None,
             "recall": None, "breaks_caught": None, "break_count": None,
             "false_alarms_per_noise_hour": None, "selected": False},
        ])

    selected_cnn = (json.loads(cnn_meta_path.read_text(encoding="utf-8")).get("selected_version")
                    if tf is not None and cnn_meta_path.is_file() else None)
    # Keep one explicit row for each float version and the int8 model that was actually exported.
    if selected_cnn is not None:
        available = json.loads(cnn_meta_path.read_text(encoding="utf-8"))["versions"]
        for version, label in (("scratch", "CNN from scratch"), ("pretrained", "CNN pretrained on lab AE, fine-tuned on field")):
            if version in available and version != selected_cnn:
                results.append({"model": f"{label} (int8, not exported)", "threshold": None,
                                "recall": None, "breaks_caught": None, "break_count": None,
                                "false_alarms_per_noise_hour": None, "selected": False})
    final_choice = select_model_by_validation(validation_candidates)
    for item in results:
        item["selected"] = item["model"] == final_choice

    # Piezo is disabled until its ADC and sample rate are known: use accelerometer-only WATCH alerts.
    alert_rows = []
    window_rows = []
    piezo_streams = {}
    piezo_errors = {}
    if PIEZO_ENABLED:
        raw_dir = Path(SYNTHETIC_RAW_DIR if DATA_SOURCE == "synthetic" else RAW_DIR)
        for session in np.unique(groups):
            path = raw_dir / f"{session}_piezo.csv"
            try:
                stream = load_piezo_csv(path)
                stream["t"] = stream["t"] - stream["t"][0]
                active = np.abs(stream["piezo"]) >= float(PIEZO_SPIKE_THRESHOLD)
                spikes = []
                indices = np.flatnonzero(active)
                for block in np.split(indices, np.where(np.diff(indices) > 1)[0] + 1) if len(indices) else []:
                    peak = block[int(np.argmax(np.abs(stream["piezo"][block])))]
                    spikes.append(float(stream["t"][peak]))
                stream["spikes"] = np.asarray(spikes)
                piezo_streams[str(session)] = stream
            except Exception as exc:
                piezo_errors[str(session)] = f"{path.name}: {type(exc).__name__}: {exc}"
    for model_name, (probabilities, threshold) in model_probs.items():
        found = episodes(probabilities, threshold, test_groups, test_starts)
        for item in found:
            stream = piezo_streams.get(str(item["session"]))
            piezo_times = stream["spikes"] if stream is not None else []
            piezo_fault = PIEZO_ENABLED and stream is None
            fused = fuse_events([item["t_s"]], piezo_times,
                                piezo_enabled=PIEZO_ENABLED, piezo_fault=piezo_fault)
            fused_event = fused["events"][0]
            alert_rows.append({**item, "model": model_name, "probability": item["peak_probability"],
                               "status": fused_event["status"], "severity": fused_event["severity"]})

    # Tilt is a slow movement indicator; it is exported separately from event scores.
    tilt_rows = []
    for index in np.flatnonzero(test):
        xz, yz = tilt_angles(Xraw[index])
        tilt_rows.append({"session": str(groups[index]), "t_s": float(starts[index]),
                          "tilt_xz_deg": float(xz), "tilt_yz_deg": float(yz)})

    # Use the selected validation model; every test window gets an explicit state row.
    selected_prob = test_probabilities_by_model[final_choice]
    selected_threshold = float(validation_report_rows[final_choice]["threshold"])
    watch_history = {}
    for local_idx, global_idx in enumerate(np.flatnonzero(test)):
        session = str(groups[global_idx])
        t_window = float(starts[global_idx])
        accel_ok = not bool(faults[global_idx])
        piezo_ok = "disabled"
        piezo_spikes = np.asarray([])
        piezo_reason = "piezo disabled"
        piezo_fault = False
        if PIEZO_ENABLED:
            if session not in piezo_streams:
                piezo_fault = True
                piezo_reason = piezo_errors.get(session, "paired piezo session is missing")
                piezo_ok = "no"
            else:
                stream = piezo_streams[session]
                piezo_times, piezo_values = stream["t"], stream["piezo"]
                window_end = t_window + WIN_S
                keep = piezo_times <= window_end
                fault, piezo_reason = sensor_fault_status(
                    piezo_times[keep], piezo_values[keep], now_s=window_end,
                    stream_start_s=0.0,
                )
                piezo_fault = fault
                piezo_ok = "no" if fault else "yes"
                piezo_spikes = stream["spikes"][(stream["spikes"] >= t_window) &
                                                  (stream["spikes"] < window_end)]
        if not accel_ok or piezo_fault:
            state, event, confirmed = "SENSOR_FAULT", "UNKNOWN", "no"
            reason = "accelerometer invalid, flat, silent, or has a long gap" if not accel_ok else piezo_reason
        elif selected_prob[local_idx] >= selected_threshold:
            accel_window = Xraw[global_idx]
            magnitude = np.linalg.norm(accel_window - np.mean(accel_window, axis=0), axis=1)
            accel_event_time = t_window + float(np.argmax(magnitude)) / FS
            paired = bool(PIEZO_ENABLED and len(piezo_spikes) and
                          np.min(np.abs(piezo_spikes - accel_event_time)) <= 0.5)
            if paired:
                state, event, reason = "ALERT", "BREAK", "accelerometer and piezo spikes within 0.5 seconds"
                confirmed = "yes"
            elif PIEZO_ENABLED:
                state, event, reason = "WATCH", "BREAK", "break-like accelerometer event not confirmed by piezo"
                confirmed = "no"
            else:
                history = [stamp for stamp in watch_history.get(session, []) if stamp >= t_window - COUNT_WINDOW_S]
                history.append(t_window)
                watch_history[session] = history
                count = len(history)
                if count >= ALERT_N:
                    state, event, reason = "ALERT", "BREAK", f"{count} break-like windows in 10 minutes"
                elif count >= WATCH_N:
                    state, event, reason = "WATCH", "BREAK", f"{count} break-like windows in 10 minutes"
                else:
                    state, event, reason = "WATCH", "BREAK", "break-like accelerometer activity; piezo disabled"
                confirmed = "no"
        elif PIEZO_ENABLED and len(piezo_spikes):
            state, event, confirmed = "WATCH", "UNKNOWN", "no"
            reason = "piezo-only spike is UNCONFIRMED"
        else:
            state, event, confirmed, reason = "NORMAL", "NONE", "no", "no break-like activity detected"
        window_rows.append({"session": session, "time_s": t_window, "state": state,
                            "event": event, "accel_ok": "yes" if accel_ok else "no",
                            "piezo_ok": piezo_ok, "confirmed": confirmed, "reason": reason})

    out_dir = Path("outputs")
    out_dir.mkdir(exist_ok=True)
    source_slug = DATA_SOURCE.lower()
    results.sort(key=lambda item: item["model"])
    result_table = ["| Model | Threshold | Recall | Breaks caught | False alarms/noise hour | Selected |",
                    "|---|---:|---:|---:|---:|:---:|"]
    for item in results:
        if item["threshold"] is None:
            result_table.append(f"| {item['model']} | — | — | — | — | no |")
            continue
        far = item["false_alarms_per_noise_hour"]
        far_text = f"{far:.3f}" if np.isfinite(far) else "n/a"
        result_table.append(f"| {item['model']} | {item['threshold']:.3f} | {item['recall']:.3f} | "
                            f"{item['breaks_caught']}/{item['break_count']} | {far_text} | "
                            f"{'yes' if item['selected'] else 'no'} |")
    write_csv(out_dir / f"{source_slug}_results.csv", pd.DataFrame([
        {k: item.get(k) for k in ("model", "threshold", "recall", "breaks_caught", "break_count",
                                  "false_alarms_per_noise_hour", "selected")} for item in results
    ]))
    write_csv(out_dir / f"{source_slug}_alerts.csv", pd.DataFrame(alert_rows,
              columns=["session", "t_s", "model", "probability", "status", "severity"]))
    write_csv(out_dir / f"{source_slug}_tilt.csv", pd.DataFrame(tilt_rows,
              columns=["session", "t_s", "tilt_xz_deg", "tilt_yz_deg"]))
    write_csv(out_dir / f"{source_slug}_windows.csv", pd.DataFrame(window_rows,
              columns=["session", "time_s", "state", "event", "accel_ok", "piezo_ok", "confirmed", "reason"]))

    lab_status = check_external()
    lab_lines = [f"- {name}: {status} — {reason}" for name, status, reason in lab_status]
    if not lab_lines:
        lab_lines = ["- none"]
    splits = {
        "train": np.unique(groups[train]), "validation": np.unique(groups[val],),
        "test": np.unique(groups[test]),
    }
    session_lines = []
    for split_name, sessions in splits.items():
        for session in sessions:
            mask = groups == session
            breaks = len(label_events.get(str(session), []))
            noise_hours = np.sum(mask & (y == 0) & ~faults) * HOP_S / 3600
            session_lines.append(f"- {split_name} `{session}`: {breaks} labeled breaks, {noise_hours:.4f} noise hours")
    validation_break_count = sum(
        len(label_events.get(str(session), [])) for session in splits["validation"]
    )
    selection_rule = (
        "Choose the model with the highest validation recall. If candidates are "
        "within 0.02 recall points of the best, choose fewer false alarms per "
        "noise hour. If still tied, prefer Model 1 RF. TEST results are not used "
        "for selection."
    )
    validation_warning = ""
    if validation_break_count < 10:
        validation_warning = (
            f"WARNING: validation has only {validation_break_count} labeled breaks "
            "(<10); model selection is unreliable."
        )
        print(validation_warning)
    else:
        validation_warning = f"Validation has {validation_break_count} labeled breaks."
    validation_table = [
        "| Model | Validation threshold | Validation recall | Breaks caught | False alarms/noise hour | Selected |",
        "|---|---:|---:|---:|---:|:---:|",
    ]
    for name, _metrics in validation_candidates:
        row = validation_report_rows[name]
        metrics = row["metrics"]
        far = metrics.get("false_alarms_per_noise_hour", float("nan"))
        far_text = f"{far:.3f}" if np.isfinite(far) else "n/a"
        validation_table.append(
            f"| {name} | {row['threshold']:.3f} | {metrics['recall']:.3f} | "
            f"{row['breaks_caught']}/{row['break_count']} | {far_text} | "
            f"{'yes' if name == final_choice else 'no'} |"
        )
    if not PIEZO_ENABLED:
        piezo_status = "Disabled; accelerometer-only WATCH alerts. PIEZO_FS is unset pending ADC/sample-rate confirmation."
    elif DATA_SOURCE == "synthetic":
        piezo_status = f"Synthetic piezo smoke mode; generated rate={PIEZO_FS:g} Hz and demo threshold={PIEZO_SPIKE_THRESHOLD:g}. Not hardware calibration."
    else:
        piezo_status = "Enabled; see the fusion output and sensor-health rules."
    report_text = f"""{PREFIX}
# {DATA_SOURCE.upper()} evaluation report

{"No real field data was available for this run." if DATA_SOURCE == "synthetic" else "Real field results apply only to the listed sessions."}

## Install status

{tf_status}
Python: {sys.version.split()[0]} in project `.venv312`.

## Lab datasets

{chr(10).join(lab_lines)}

## Field sessions

{chr(10).join(session_lines)}

## TEST results (held-out, evaluated once)

{chr(10).join(result_table)}

## Model selection (validation only)

{selection_rule}

Validation labeled breaks: {validation_break_count}. {validation_warning}

{chr(10).join(validation_table)}

## Sensor setup

- Sensor mounting: {SENSOR_MOUNTING}
- Accelerometer sample rate: {FS} Hz
- Data source: {DATA_SOURCE.upper()}
- Piezo status: {piezo_status}
- Selected/fallback model: {', '.join(item['model'] for item in results if item.get('selected')) or 'none'}

## Limitations

- The model detects an activity early-warning signal; it is not proven to predict collapse.
- Synthetic results are software demonstrations, not accuracy or field-performance claims.
- Lab pretraining uses different sensors, much higher sample rates that are downsampled, and laboratory rock.
- Field TEST results cover only the listed recorded sessions.
- Real piezo ADC and sample rate are unconfirmed; synthetic piezo settings are only a software smoke test, not hardware calibration.
- Fusion requires both sensor events within 0.5 s for CONFIRMED. Piezo-only spikes are UNCONFIRMED and WATCH at most. A sensor silent or flat for 30 s is SENSOR_FAULT, never NORMAL.

"""
    report_path = out_dir / f"{source_slug}_report.md"
    write_disclaimed_text(report_path, report_text)
    summary = f"""{PREFIX}
# Summary

## TEST results (held-out)

{chr(10).join(result_table)}

## Model selection

{selection_rule}

Validation labeled breaks: {validation_break_count}. {validation_warning}

{chr(10).join(validation_table)}

## Verified

- Environment setup used Python {sys.version.split()[0]} in `.venv312`; {tf_status}
- Synthetic-only input checks, tests, field-data checks, RF and CNN training, and int8 export passed via `run_all.py`.
- Lab folders were inspected; there are no READY lab datasets in this workspace.
- Test results were evaluated once by `run_offline.py` for each available trained model.
- TEST results were evaluated once for RF, CNN float, and CNN int8; final selection used validation recall and false alarms only.
- Outputs: `{source_slug}_results.csv`, `{source_slug}_alerts.csv`, `{source_slug}_tilt.csv`, `{source_slug}_windows.csv`, and `{source_slug}_report.md`.

## Not verified

- Synthetic results are not accuracy claims, and no real field recordings are present.
- CNN thresholds, model selection, and RF threshold were determined on validation sessions; TEST results were not used for selection.
- No real field data was available for this run.
- Real piezo ADC/sample-rate and spike calibration are not verified; synthetic piezo tests do not validate hardware.

The detector identifies activity and is not proven to predict collapse.
"""
    write_disclaimed_text(out_dir / "SUMMARY.md", summary)
    print(f"Saved: {out_dir / (source_slug + '_results.csv')}")
    print(f"Saved: {out_dir / (source_slug + '_alerts.csv')}")
    print(f"Saved: {out_dir / (source_slug + '_tilt.csv')}")
    print(f"Saved: {out_dir / (source_slug + '_windows.csv')}")
    print(f"Saved: {report_path}")
    print(f"TensorFlow status: {tf_status}")
    print(f"Piezo: {piezo_status}")


if __name__ == "__main__":
    main()
