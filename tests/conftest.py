import os
import sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

@pytest.fixture
def test_audio_path(tmp_path):
    return "/tmp/test-valid.wav"

@pytest.fixture
def short_audio_path(tmp_path):
    return "/tmp/test-short.wav"

@pytest.fixture
def silent_audio_path(tmp_path):
    return "/tmp/test-silent.wav"

@pytest.fixture
def db_path(tmp_path):
    return str(tmp_path / "test.db")

@pytest.fixture
def setup_test_audio():
    os.system("ffmpeg -f lavfi -i 'sine=frequency=440:duration=180' -y /tmp/test-valid.wav >/dev/null 2>&1")
    os.system("ffmpeg -f lavfi -i 'sine=frequency=440:duration=30' -y /tmp/test-short.wav >/dev/null 2>&1")
    os.system("ffmpeg -f lavfi -i 'anullsrc=r=16000:cl=mono:duration=180' -y /tmp/test-silent.wav >/dev/null 2>&1")
    yield
    for f in ["/tmp/test-valid.wav", "/tmp/test-short.wav", "/tmp/test-silent.wav"]:
        if os.path.exists(f):
            os.remove(f)

@pytest.fixture
def client():
    """FastAPI test client with test database."""
    from fastapi.testclient import TestClient
    from src.main import app
    from src.models.database import init_db

    test_db = "/tmp/test_ctae.db"
    if os.path.exists(test_db):
        os.remove(test_db)

    from src import config
    config.DATABASE_URL = f"sqlite:///{test_db}"

    init_db()

    return TestClient(app)