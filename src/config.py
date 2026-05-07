import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
TEMP_DIR = os.getenv("TEMP_DIR", "/tmp/ctae")

HF_TOKEN = os.getenv("HF_TOKEN", "")

WHISPER_MODEL = os.getenv("WHISPER_MODEL", "small")
WHISPER_DEVICE = os.getenv("WHISPER_DEVICE", "cpu")
WHISPER_COMPUTE_TYPE = os.getenv("WHISPER_COMPUTE_TYPE", "int8")

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma4:e4b")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///ctae.db")

MAX_CONCURRENT_JOBS = int(os.getenv("MAX_CONCURRENT_JOBS", "2"))

MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "50"))
AUDIO_MIN_DURATION_SEC = int(os.getenv("AUDIO_MIN_DURATION_SEC", "120"))
AUDIO_MAX_DURATION_SEC = int(os.getenv("AUDIO_MAX_DURATION_SEC", "600"))
ALLOWED_AUDIO_FORMATS = [".mp3", ".wav", ".m4a", ".ogg"]

AUDIO_SILENCE_RMS_DB = float(os.getenv("AUDIO_SILENCE_RMS_DB", "-45.0"))

CLEANUP_AFTER_HOURS = int(os.getenv("CLEANUP_AFTER_HOURS", "24"))

CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:8000").split(",")

PRIMARY_USER = os.getenv("PRIMARY_USER", "PRIMARY_USER")

OMP_NUM_THREADS = int(os.getenv("OMP_NUM_THREADS", "8"))
