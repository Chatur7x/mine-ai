# URFS Monitoring (Flutter, Android)

Built from the StrataWatch Figma design (`design/figma-ready/`,
Figma file `a8r3BHjdNmfzzna08bLEt8`), in light and dark themes.

The map and device data are **synthetic demo data**: there is no
verified live sensor protocol, route-geometry API or field-validated
model in this repository. Live polling (backend + Supabase, see below)
runs at app level while foregrounded and feeds the status pills,
graphs and Warning/Critical alerts on every screen; its scores come
from a synthetic-trained model and are not validated for real mine
conditions or safety decisions.

## Screens

- **Map** (main screen) — full-screen custom-painted tunnel map under a
  frosted-glass header with a mine selector (6 sites, each with its own
  three probes) and two views: **Route** (portrait schematic: primary
  route, junctions, access branches, numbered devices 1–3) and
  **Mine Plan** (level drifts LV 280/260/240, ramp, vent raise, stope
  blocks; selected device's level highlighted). Drag to pan, pinch to
  zoom, `+`/`−`/FIT controls at the bottom-right, compass and legend.
  Tap a marker → animated zoom + compact card with live status pill;
  tap again → full device page with LIVE STREAM status
  (OK/WARNING/CRITICAL) and ax/ay/az waveform graph. The live stream
  itself is the single shared backend/Supabase feed.
- **Devices** — device list: tap a row → larger box opens directly
  beneath that row → tap it → full page.
- **Advanced** (⋮ menu, top-right) — latest experimental window result
  (`GET /v1/live/latest` and/or Supabase `node1`, polished every 2s
  while foregrounded), waveform graph, theme toggle, and a
  **Show demo alert** button that instantly fires a Warning alert.
  Endpoints are build-time dart-defines only; there is no address field.
- **Device detail (full page)** — full-bleed map centred on the device
  (still pannable/pinch-zoomable), location + connected state.

There are deliberately **no** history screens, quick actions or
rock-activity charts. Status changes into Warning/Critical raise an
iOS-style alert popup with alarm sound (also over the lock screen)
until dismissed.

## Architecture

- Flutter / Dart, Material 3 customised to the Figma palette
  (cream `#F7F3E9`, purple `#7056A8`, gold `#C79B45`; dark `#171521` /
  `#B8A0E6`). Light/dark toggle lives on the Advanced screen.
- Riverpod for state (theme, navigation, selected probe, probe cache).
- Drift over SQLite caches **probe metadata + latest status only**
  (`lib/data/database.dart`). Raw high-rate sensor streams are never
  stored in SQLite.
- Data boundaries: `ProbeSource` (`lib/data/probe_repository.dart`) for
  map/devices demo data, and `LiveSource` (`lib/data/live_repository.dart`)
  + `LiveNotifier` polling for live data. Widgets never do raw HTTP.
  Polling runs at app level while foregrounded (paused in background),
  feeding status pills, graphs and alerts on every screen. A real
  gateway implements these interfaces later; the UI does not change.
- Endpoints are build-time only: `--dart-define=API_BASE_URL=...` for the
  laptop backend and/or `--dart-define=SUPABASE_URL=...` +
  `--dart-define=SUPABASE_ANON_KEY=...` for Supabase `node1` (see
  `--dart-define-from-file`). Map/devices data comes from
  `DemoProbeSource` only; `POST /v1/demo/predict` is never called.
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

The Advanced screen expects one server on port 8080 serving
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

Run only one of them at a time (same port). For the laptop backend, the
phone and laptop must be on the same Wi-Fi/LAN and the build must be
configured with `--dart-define=API_BASE_URL=http://<laptop-LAN-IP>:8080`
(or use Supabase `node1`, which needs no LAN).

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
