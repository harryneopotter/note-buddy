import pytest
from src.services.health import check_ffmpeg, system_health

def test_check_ffmpeg():
    assert check_ffmpeg() is True

def test_system_health():
    health = system_health()
    assert "redis" in health
    assert "ollama" in health
    assert "ffmpeg" in health
    assert "hf_token" in health
    assert health["ffmpeg"] is True