"""Konstanta aplikasi. Tidak berisi logika DSP."""

from __future__ import annotations

from pathlib import Path

APP_NAME = "VoiceShift"
APP_TAGLINE = "Transformasi Karakter Suara Berbasis DSP"
APP_VERSION = "0.2.0"

BASE_DIR = Path(__file__).resolve().parent.parent
THEME_PATH = BASE_DIR / "assets" / "styles" / "theme.qss"
CONFIG_DIR = BASE_DIR / "config"
USER_PRESETS_PATH = CONFIG_DIR / "user_presets.json"

DATA_DIR = BASE_DIR / "data"
INPUT_DIR = DATA_DIR / "input"
OUTPUT_DIR = DATA_DIR / "output"
TEMP_DIR = DATA_DIR / "temp"
LOG_DIR = BASE_DIR / "logs"

WINDOW_MIN_WIDTH = 1120
WINDOW_MIN_HEIGHT = 640
WINDOW_DEFAULT_WIDTH = 1280
WINDOW_DEFAULT_HEIGHT = 900

# Kontrak audio internal (dipakai mulai L2/L3)
AUDIO_DTYPE = "float32"
MAX_INPUT_DURATION_S = 600.0
MAX_INPUT_SIZE_MB = 100

RECORDING_SAMPLE_RATE = 48000
RECORDING_CHANNELS = 1
RECORDING_MAX_DURATION_S = 300.0
RECORDING_MIN_DURATION_S = 0.5

PITCH_MIN_SEMITONE = -12
PITCH_MAX_SEMITONE = 12

# Parameter karakter (V2). Formant dinyatakan relatif terhadap suara sumber:
# 1.0 = mempertahankan ukuran rongga sumber, >1 = rongga terasa lebih kecil.
FORMANT_RATIO_MIN = 0.80
FORMANT_RATIO_MAX = 1.25

TIMBRE_TILT_MIN_DB_PER_OCT = -6.0
TIMBRE_TILT_MAX_DB_PER_OCT = 6.0

COMPRESSION_MIN = 0.0
COMPRESSION_MAX = 1.0

TARGET_F0_MIN_HZ = 80.0
TARGET_F0_MAX_HZ = 450.0

PREPROCESS_HEADROOM_DBFS = -6.0
OUTPUT_PEAK_DBFS = -1.0

# Adaptive spectral gain (V2.1.1 L4). Parameter ini hanya dipakai stage
# opsional; nilai default membuat stage bypass.
ADAPTIVE_PROFILES_PATH = CONFIG_DIR / "adaptive_profiles.json"
ADAPTIVE_BANDS_HZ = (
    (80.0, 300.0),
    (300.0, 800.0),
    (800.0, 2000.0),
    (2000.0, 4000.0),
    (4000.0, 8000.0),
)
ADAPTIVE_N_FFT = 2048
ADAPTIVE_HOP = 512
ADAPTIVE_SMOOTHING_MS = 250.0
ADAPTIVE_CLAMP_DB = 12.0
ADAPTIVE_ATTENUATION_FLOOR_DB = -15.0
ADAPTIVE_BOOST_CEILING_DB = 12.0
ADAPTIVE_MIN_DURATION_S = 1.0
ADAPTIVE_FADE_MS = 20.0
