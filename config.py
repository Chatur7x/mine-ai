"""Project settings. Change FS to the measured recording rate."""
import os

FS = 1000
WIN_S = 1.0
WIN = int(FS * WIN_S)
HOP_S = 0.25

BAND_ALL = (1.0, 200.0)
BAND_LOW = (1.0, 10.0)
BAND_MID = (10.0, 50.0)
BAND_HIGH = (50.0, 200.0)

RAW_DIR = "data/real/raw"
LABELS = "data/real/labels.csv"
MODEL_DIR = "models"

TEST_SESSIONS = ["s09", "s10"]
VAL_SESSIONS = ["s07", "s08"]
TARGET_RECALL = 0.90
MODEL_RECALL_TIE_TOLERANCE = 0.02

# Use "real" only when data/raw and labels.csv contain your field recordings.
DATA_SOURCE = "synthetic"
SYNTHETIC_RAW_DIR = "data/synthetic/raw"
SYNTHETIC_LABELS = "data/synthetic/labels.csv"

# Optional laboratory acoustic-emission pretraining. Public data is never downloaded by code.
LAB_PRETRAIN = True
LAB_DATASETS = ["oshima", "stanford", "lbnl"]
LAB_EXCLUDED = ["rock_impact_4tu", "ucl", "purdue"]
LAB_RAW_DIR = "data/external"
LAB_FS_MIN = 2000
LAB_EVENT_HALF_S = 0.25
LAB_NEG_GAP_S = 2.0
SENSOR_MOUNTING = "UNSPECIFIED"

# Piezo acquisition is disabled until its ADC and sample rate are confirmed.
PIEZO_ENABLED = os.environ.get("MINE_AI_PIEZO_ENABLED", "0").strip().lower() in {"1", "true", "yes"}
PIEZO_FS = float(os.environ["MINE_AI_PIEZO_FS"]) if os.environ.get("MINE_AI_PIEZO_FS") else None
PIEZO_SPIKE_THRESHOLD = (float(os.environ["MINE_AI_PIEZO_SPIKE_THRESHOLD"])
                         if os.environ.get("MINE_AI_PIEZO_SPIKE_THRESHOLD") else None)
SYNTHETIC_PIEZO_SPIKE_THRESHOLD = 0.25
WATCH_N = 3
ALERT_N = 5
COUNT_WINDOW_S = 600
