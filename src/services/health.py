import subprocess
import os
from src.config import REDIS_URL, OLLAMA_HOST
from src.services.errors import ConfigurationError


def check_redis() -> bool:
    """Ping Redis, return True/False."""
    try:
        import redis
        r = redis.from_url(REDIS_URL, socket_timeout=3)
        r.ping()
        return True
    except Exception:
        return False


def check_ollama() -> bool:
    """Check Ollama server is reachable."""
    try:
        import ollama
        client = ollama.Client(host=OLLAMA_HOST)
        client.list()
        return True
    except Exception:
        return False


def check_ffmpeg() -> bool:
    """Verify ffmpeg binary exists."""
    try:
        result = subprocess.run(
            ["ffmpeg", "-version"],
            capture_output=True,
            timeout=10,
        )
        return result.returncode == 0
    except Exception:
        return False


def check_hf_token() -> bool:
    """Verify HF_TOKEN is set and non-empty."""
    from src.config import HF_TOKEN
    return bool(HF_TOKEN and HF_TOKEN.strip() and HF_TOKEN != "your_huggingface_token_here")


def system_health() -> dict:
    """
    Aggregate all health checks.
    Returns dict with service -> status.
    """
    return {
        "redis": check_redis(),
        "ollama": check_ollama(),
        "ffmpeg": check_ffmpeg(),
        "hf_token": check_hf_token(),
    }


def run_startup_checks() -> None:
    """
    Verify all dependencies on app start.
    Raises ConfigurationError with clear message if critical dependency missing.
    """
    from src.config import HF_TOKEN
    
    issues = []
    
    if not check_ffmpeg():
        issues.append("ffmpeg not found — install with: sudo apt install ffmpeg")
    if not check_redis():
        issues.append("Redis not reachable — ensure redis-server is running")
    if not check_ollama():
        issues.append("Ollama not reachable — run: ollama serve")
    if not check_hf_token():
        issues.append("HF_TOKEN not set — create token at huggingface.co/settings/tokens")
    
    if issues:
        raise ConfigurationError("Startup failed:\n" + "\n".join(f"  - {i}" for i in issues))