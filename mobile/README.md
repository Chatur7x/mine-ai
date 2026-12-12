# URFS Monitoring (Flutter, Android)

Built from the StrataWatch Figma design (`design/figma-ready/`,
Figma file `a8r3BHjdNmfzzna08bLEt8`), in light and dark themes.

The map and device data are **synthetic demo data** (labelled
"SYNTHETIC DEMO ONLY" in the app): there is no verified live sensor
protocol, route-geometry API or field-validated model in this repository.
The LIVE tab polls the demo API's experimental latest-result endpoint
(see below); its scores come from a synthetic-trained model and are not
validated for real mine conditions or safety decisions.

## Screens

- **Map** (main screen) — full-screen custom-painted tunnel map under a
  frosted-glass header with a mine selector (6 sites, each with its own
  three probes) and two views: **Route** (portrait schematic: primary
  route, junctions, access branches, numbered devices 1–3) and
  **Mine Plan** (level drifts LV 280/260/240, ramp, vent raise, stope
  blocks; selected device's level highlighted). Drag to pan, pinch to
  zoom, `+`/`−`/FIT controls, compass, legend, and a LAYERS cycle
  (Standard / Focus / Minimal). Tap a marker → animated zoom + compact
  card with live status pill; tap again → full device page with
  LIVE STREAM status (OK/WARNING/CRITICAL) and ax/ay/az waveform graph.
  The live stream itself is the single shared backend/Supabase feed.
- **Devices** — device list: tap a row → larger box → tap it → full page.
- **Live** — latest experimental window result from the demo API
  (`GET /v1/live/latest`, refreshed every second when `API_BASE_URL` is
  set); synthetic-trained model, not field validated.
- **Device detail (full page)** — full-bleed map centred on the device
  (still pannable/pinch-zoomable), location + connected state.

There are deliberately **no** alert/history screens, quick actions,
emergency warnings or rock-activity charts (removed from the design).

## Architecture

- Flutter / Dart, Material 3 customised to the Figma palette
  (cream `#F7F3E9`, purple `#7056A8`, gold `#C79B45`; dark `#171521` /
  `#B8A0E6`). Light/dark toggle is the icon button in each screen header.
- Riverpod for state (theme, navigation, selected probe, probe cache).
- Drift over SQLite caches **probe metadata + latest status only**
  (`lib/data/database.dart`). Raw high-rate sensor streams are never
  stored in SQLite.
- Data boundaries: `ProbeSource` (`lib/data/probe_repository.dart`) for
  map/devices demo data, and `LiveSource` (`lib/data/live_repository.dart`)
  + `LiveNotifier` polling for the LIVE tab. Widgets never do raw HTTP.
  Polling runs only while the LIVE tab is active. A real gateway
  implements these interfaces later; the UI does not change.
- API base URL: `--dart-define=API_BASE_URL=...` (see below), or type the
  laptop address on the LIVE tab. Map/devices data comes from
  `DemoProbeSource` only. The LIVE tab polls `GET /v1/live/latest`;
  `POST /v1/demo/predict` is never called by the app.
- Application ID: `com.urfs.monitoring`.

## Prerequisites

- Flutter SDK (stable) with Android SDK / emulator or a physical device.
  On the machine used for this handoff Flutter 3.47.7 / Dart 3.13.5 was
  found at `D:\flutter\bin` (not on PATH) with Android SDK 36; Android
  licenses were not accepted there, so `flutter build apk` may stop at
  license acceptance until you run `flutter doctor --android-licenses`.
- The `mobile/android` scaffold is generated (by `flutter create`).

## Run

From `mobile/` (add your Flutter `bin` to PATH, or call it by full path):

```powershell
flutter pub get
# Only needed after editing lib/data/database.dart:
dart run build_runner build
flutter analyze
flutter test
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8080
```

- Android emulator: `10.0.2.2:8080` reaches the dev machine's localhost.
- Physical phone: use the dev machine's LAN IP instead of `10.0.2.2`,
  with both devices on an allowed network.

## Live server (repo root, Python)

The LIVE tab expects one server on port 8080 serving
`GET /v1/live/latest` (experimental, synthetic-trained model):

```powershell
# With the ESP32 on USB serial (serves latest predictions over LAN;
# --supabase also posts each reading with status 1=OK/2=Warning/3=Critical
# derived from the latest prediction):
python live_esp32.py --port COM7 --serve --supabase --http-port 8080

# Or the model-only demo API (health + /v1/demo/predict; its
# /v1/live/latest stays in WAITING state):
pip install -r requirements-api.txt
uvicorn api.app:app --host 0.0.0.0 --port 8080
```

Run only one of them at a time (same port). The phone and laptop must be
on the same Wi-Fi/LAN; enter `http://<laptop-LAN-IP>:8080` on the LIVE tab.

## Release signing

Release builds read `android/key.properties` if present (git-ignored)
and fall back to the debug key otherwise — a debug-fallback build is
**not** distributable. To sign properly, once:

```powershell
keytool -genkey -v -keystore android/upload-keystore.jks -keyalg RSA `
  -keysize 2048 -validity 10000 -alias urfs
# Create android/key.properties:
#   storePassword=<password>
#   keyPassword=<password>
#   keyAlias=urfs
#   storeFile=../upload-keystore.jks
```

Back up the keystore and passwords outside the repo — losing them means
you can never update the published app. Then:

```powershell
flutter build appbundle --release   # Play Store (.aab)
flutter build apk --release         # direct install (.apk)
```

## Still needed for actual live readings

- Real field recordings/labels and a field-validated model (the current
  `FS = 1000 Hz` and all model metadata are synthetic).
- Verified sensor hardware protocol: device/ADC sample rate, units,
  mounting orientation, piezo calibration (`PIEZO_ENABLED`, thresholds),
  and an ingestion/gateway service that reduces streams to latest status.
- Route/tunnel geometry source (today's map geometry is concept art from
  the design, with hand-placed probe coordinates).
- A `ProbeSource` implementation backed by that gateway, replacing
  `DemoProbeSource`; until then keep the demo labelling.
