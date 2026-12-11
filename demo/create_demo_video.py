"""Render a narrated, synthetic-data product walkthrough as an MP4."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "demo_video"
W, H = 1280, 720
BG = (10, 17, 27)
PANEL = (19, 30, 44)
MUTED = (153, 171, 190)
WHITE = (237, 244, 250)
TEAL = (66, 220, 189)
AMBER = (255, 190, 83)
RED = (255, 107, 107)

SCENES = [
    ("A quieter way to watch the rock", "Underground Rockfall Activity Monitor", "A research prototype for sensor activity, signal quality and clearer operator decisions.", "Mine monitoring prototype / 01", "Welcome to the underground rockfall activity monitor. This research prototype turns vibration readings into activity states and sensor health checks. This demo uses generated data only. The system does not predict collapse and has not been validated in an operating mine."),
    ("The challenge underground", "Signals are only useful when they can be trusted.", "Changing vibration can be difficult to distinguish from equipment noise, movement or a failing sensor.", "CONTEXT / FIELD REALITY", "Underground vibration has many possible sources. A spike may be equipment noise, while a quiet stream may mean the sensor has stopped working. The prototype therefore checks input quality alongside activity, making sensor problems visible in its output."),
    ("Two signal paths", "Accelerometer  ·  optional piezo", "t, ax, ay, az  →  motion windows       t, piezo  →  impact signal", "INPUT / SENSOR CSV", "The primary input is time and three accelerometer axes. Piezo can add another signal after its hardware sample rate and threshold are measured. It is disabled by default, so this demo makes no claim about uncalibrated hardware."),
    ("From samples to a state", "Validate  →  window  →  classify  →  explain", "Input checks       signal windows       activity logic       state + reason", "PIPELINE / OVERVIEW", "Files are checked for expected columns, increasing timestamps and healthy sensor streams. Valid data is analyzed in short windows. The output reports a state and reason, giving reviewers context about both activity and input health."),
    ("Know when the sensor goes quiet", "Bad input must not look like a safe reading.", "FLAT STREAM     →     SENSOR_FAULT       ·       LONG GAP     →     SENSOR_FAULT", "SAFETY BEHAVIOR / INPUT QUALITY", "Flat readings and long gaps become sensor faults, not normal activity. Short gaps can be handled separately. Malformed columns and timestamps produce named errors, keeping input problems visible instead of reassuring."),
    ("A useful review vocabulary", "NORMAL     WATCH     ALERT     SENSOR_FAULT", "Activity states summarize windows; sensor faults take priority over classification.", "OUTPUT / STATE MODEL", "The output uses normal, watch, alert and sensor fault. Activity rules use accelerometer patterns and event counts; calibrated paired sensor events may also contribute. Sensor faults take priority. These are prototype activity labels, not hazard ratings or safety instructions."),
    ("A synthetic session", "Example output from generated test data", "WATCH   18 windows       NORMAL   42 windows       SENSOR_FAULT   2 windows", "DEMO VIEW / SIMULATED SESSION", "This example groups session windows by state using generated repository data. It demonstrates software workflow and fault handling, not mine measurements. Its state counts do not describe real-world risk."),
    ("Models are compared carefully", "Validation guides selection. Held-out test is reported once.", "Validation sessions  →  choose by recall, then false alarms/hour  →  TEST report", "EVALUATION / MODEL SELECTION", "The project compares Random Forest and convolutional neural network variants. A predeclared validation rule selects by recall, then false alarms per noise hour. Held-out test results are reported afterward and do not drive selection. Synthetic evaluation cannot establish field performance."),
    ("What the current results mean", "Software checks passed on synthetic examples.", "SYNTHETIC DATA   ·   NOT FIELD ACCURACY   ·   NO COLLAPSE PREDICTION CLAIM", "RESULTS / READ WITH CONTEXT", "Software checks and synthetic training completed on generated examples. These confirm tested code paths, not accuracy. This run has no real mine recordings and provides no evidence of collapse prediction. Keep the synthetic label visible when sharing results."),
    ("What field readiness requires", "Real sessions. Labels. Calibration. Review.", "6+ real sessions     50+ labeled breaks     sensor baselines     verified mounting", "NEXT STEPS / DATA READINESS", "Field study needs at least six real sessions, fifty labeled breaks, quiet and noise baselines, verified mounting, and calibrated piezo settings if used. Geotechnical and safety specialists should review the measurements and alert logic before a controlled study."),
    ("Activity monitoring, with honest limits", "A prototype to investigate, validate and improve.", "Underground Rockfall Activity Monitor     /     SYNTHETIC SOFTWARE DEMO", "CLOSING / RESEARCH PROTOTYPE", "This prototype detects sensor activity and reports input health. It is not proven to predict rockfall or collapse, and does not replace geotechnical monitoring or emergency response. Next steps are field evidence, careful calibration and expert review. Thank you."),
]


def font(size: int, bold: bool = False):
    paths = [r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"]
    for path in paths:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def draw_scene(index: int, row: tuple[str, ...]) -> Image.Image:
    title, subtitle, details, tag, narration = row
    im = Image.new("RGB", (W, H), BG)
    px = im.load()
    for y in range(H):
        for x in range(W):
            glow = max(0, 1 - math.sqrt(((x - 1040) / 760) ** 2 + ((y - 90) / 540) ** 2))
            px[x, y] = (10 + int(glow * 6), 17 + int(glow * 13), 27 + int(glow * 20))
    d = ImageDraw.Draw(im, "RGBA")
    # Subtle underground strata and sensor grid.
    for n in range(8):
        yy = 390 + n * 48
        pts = [(x, int(yy + 11 * math.sin(x / 120 + n * 0.8) + 7 * math.sin(x / 53 + n))) for x in range(0, W + 1, 8)]
        d.line(pts, fill=(69, 96, 112, 35), width=1)
    d.rectangle((0, 0, W, 62), fill=(8, 14, 23, 240))
    d.ellipse((32, 23, 47, 38), fill=TEAL)
    d.text((59, 20), "STRATA   /   ROCK ACTIVITY MONITOR", font=font(18, True), fill=WHITE)
    d.text((1010, 21), "PROTOTYPE     •     SYNTHETIC", font=font(14, True), fill=AMBER)
    d.text((70, 105), tag, font=font(15, True), fill=TEAL)
    d.text((70, 150), title, font=font(43, True), fill=WHITE)
    d.text((72, 220), subtitle, font=font(23), fill=(193, 210, 224))
    d.rounded_rectangle((70, 304, 1210, 588), radius=18, fill=PANEL, outline=(55, 77, 97, 210), width=1)
    # Draw a bespoke visual for each story beat.
    if index in (2, 6):
        colors = [TEAL, (104, 164, 235), AMBER]
        for line_i, color in enumerate(colors):
            vals = [math.sin(t * .034 + line_i * 1.2) * 22 + math.sin(t * .112 + line_i) * 9 for t in range(500)]
            if index == 6:
                vals = [v * (1 + (1.8 if 175 < t < 187 else 0)) for t, v in enumerate(vals)]
            pts = [(95 + t * 2.18, int(450 + line_i * 55 + v)) for t, v in enumerate(vals)]
            d.line(pts, fill=(*color, 205), width=2)
        d.text((105, 324), "LIVE SIGNAL PREVIEW     /     GENERATED SAMPLE", font=font(14, True), fill=MUTED)
        d.line((475, 347, 475, 555), fill=(100, 123, 143, 75), width=1)
        d.text((510, 348), "SESSION STATE", font=font(14, True), fill=MUTED)
        labels = [("NORMAL", TEAL), ("WATCH", AMBER), ("SENSOR_FAULT", RED)]
        for j, (label, c) in enumerate(labels):
            d.rounded_rectangle((518, 390 + j * 48, 535, 407 + j * 48), radius=6, fill=c)
            d.text((550, 388 + j * 48), label, font=font(19, True), fill=WHITE)
    elif index in (4,):
        for j, (label, value, c) in enumerate([("Flat stream", "SENSOR_FAULT", RED), ("Long gap", "SENSOR_FAULT", RED), ("Short gap", "INTERPOLATED", TEAL)]):
            y = 365 + j * 61
            d.text((104, y), label, font=font(21, True), fill=WHITE)
            d.rounded_rectangle((490, y - 7, 1130, y + 32), radius=9, fill=(31, 47, 63, 255))
            d.text((520, y), value, font=font(17, True), fill=c)
    elif index in (5,):
        states = [("NORMAL", "Baseline activity", TEAL), ("WATCH", "Activity pattern for review", AMBER), ("ALERT", "Multiple event logic", RED), ("SENSOR_FAULT", "Input health overrides", (161, 182, 204))]
        for j, (name, desc, color) in enumerate(states):
            x = 100 + (j % 2) * 535
            y = 363 + (j // 2) * 88
            d.rounded_rectangle((x, y, x + 490, y + 65), radius=12, fill=(26, 41, 57, 255), outline=(*color, 130), width=1)
            d.ellipse((x + 19, y + 23, x + 35, y + 39), fill=color)
            d.text((x + 50, y + 9), name, font=font(17, True), fill=WHITE)
            d.text((x + 50, y + 34), desc, font=font(14), fill=MUTED)
    elif index in (7,):
        steps = [("TRAIN", "Fit candidates"), ("VALIDATE", "Select by rule"), ("TEST", "Report once")]
        for j, (name, desc) in enumerate(steps):
            x = 110 + j * 355
            d.rounded_rectangle((x, 388, x + 260, 502), radius=16, fill=(28, 45, 61, 255), outline=(*TEAL, 120), width=1)
            d.text((x + 24, 408), f"0{j + 1} / {name}", font=font(19, True), fill=TEAL if j < 2 else AMBER)
            d.text((x + 24, 450), desc, font=font(18), fill=WHITE)
            if j < 2:
                d.line((x + 274, 445, x + 334, 445), fill=(*MUTED, 180), width=2)
                d.polygon([(x + 334, 445), (x + 324, 439), (x + 324, 451)], fill=MUTED)
    elif index in (8, 9):
        blocks = [("SYNTHETIC", "Generated examples", AMBER), ("SOFTWARE", "Pipeline checks", TEAL), ("FIELD DATA", "Not yet available", RED)] if index == 8 else [("REAL SESSIONS", "6 or more", TEAL), ("LABELED BREAKS", "50 or more", TEAL), ("CALIBRATION", "Mount + piezo", AMBER)]
        for j, (label, sub, c) in enumerate(blocks):
            x = 105 + j * 362
            d.rounded_rectangle((x, 383, x + 315, 500), radius=16, fill=(29, 45, 61, 255), outline=(*c, 140), width=1)
            d.text((x + 21, 405), label, font=font(17, True), fill=c)
            d.text((x + 21, 451), sub, font=font(20, True), fill=WHITE)
    else:
        d.text((102, 364), details, font=font(24, True), fill=WHITE)
        # Sensor-to-dashboard iconography.
        for x, label, c in [(142, "ACCELEROMETER", TEAL), (468, "SIGNAL CHECK", (108, 174, 235)), (790, "ACTIVITY STATE", AMBER)]:
            d.rounded_rectangle((x, 431, x + 250, 520), radius=13, fill=(28, 44, 60, 255), outline=(*c, 150), width=1)
            d.text((x + 18, 463), label, font=font(16, True), fill=c)
        for x in [404, 727]:
            d.line((x, 476, x + 48, 476), fill=(147, 170, 191, 170), width=2)
            d.polygon([(x + 48, 476), (x + 38, 470), (x + 38, 482)], fill=(147, 170, 191, 170))
    # Persistent provenance ribbon.
    d.rectangle((0, 650, W, H), fill=(8, 14, 23, 240))
    d.text((70, 673), "SYNTHETIC SOFTWARE DEMO  ·  NOT FIELD VALIDATION  ·  NOT A COLLAPSE PREDICTOR", font=font(15, True), fill=AMBER)
    d.text((1168, 674), f"{index + 1:02d} / {len(SCENES):02d}", font=font(14), fill=MUTED)
    return im


def synthesize(text: str, destination: Path) -> None:
    escaped = text.replace("'", "''")
    ps = "$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Rate=1; $s.Volume=92; $s.SetOutputToWaveFile('" + str(destination).replace("'", "''") + "'); $s.Speak('" + escaped + "'); $s.Dispose()"
    result = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or "Windows speech synthesis failed")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    transcript = ["UNDERGROUND ROCKFALL ACTIVITY MONITOR — 3–4 MINUTE DEMO", "", "On-screen note: SYNTHETIC SOFTWARE DEMO — NOT FIELD VALIDATION — NOT A COLLAPSE PREDICTOR", ""]
    clips = []
    total_seconds = 0.0
    for i, row in enumerate(SCENES):
        title, subtitle, details, tag, narration = row
        wav_path = OUT / f"narration_{i + 1:02d}.wav"
        png_path = OUT / f"scene_{i + 1:02d}.png"
        mp4_path = OUT / f"clip_{i + 1:02d}.mp4"
        synthesize(narration, wav_path)
        draw_scene(i, row).save(png_path)
        with wave.open(str(wav_path), "rb") as wf:
            duration = wf.getnframes() / wf.getframerate()
        duration += 1.05
        # Still frame with subtle, slow camera push and a brief fade at scene-in.
        frames = math.ceil(duration * 24)
        vf = f"zoompan=z='min(zoom+0.00012,1.025)':d={frames}:s=1280x720:fps=24,fade=t=in:st=0:d=0.35,format=yuv420p"
        cmd = [ffmpeg, "-y", "-loop", "1", "-framerate", "24", "-i", str(png_path), "-i", str(wav_path), "-vf", vf, "-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", "22", "-c:a", "aac", "-b:a", "128k", "-shortest", str(mp4_path)]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        cap = cv2.VideoCapture(str(mp4_path))
        clip_duration = cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS)
        cap.release()
        # Keep transcript chapter marks aligned with the encoded video timeline.
        start = int(total_seconds)
        transcript.extend([f"{start // 60:02d}:{start % 60:02d} — {title}", narration, ""])
        total_seconds += clip_duration
        clips.append(mp4_path)
    concat = OUT / "clips.txt"
    concat.write_text("\n".join(f"file '{p.as_posix()}'" for p in clips), encoding="utf-8")
    final = ROOT / "outputs" / "rockfall_activity_monitor_demo.mp4"
    subprocess.run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat), "-c", "copy", str(final)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    (ROOT / "demo" / "VIDEO_TRANSCRIPT.txt").write_text("\n".join(transcript), encoding="utf-8")
    if OUT.resolve() == (ROOT / "outputs" / "demo_video").resolve() and OUT.exists():
        shutil.rmtree(OUT)
    print(json.dumps({"video": str(final), "duration_seconds": round(total_seconds, 1), "size_bytes": final.stat().st_size, "scenes": len(SCENES), "transcript": str(ROOT / 'demo' / 'VIDEO_TRANSCRIPT.txt')}, indent=2))


if __name__ == "__main__":
    main()
