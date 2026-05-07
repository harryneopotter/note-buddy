import pytest
import subprocess

def test_upload_rejects_short_audio(client):
    subprocess.run(
        ["ffmpeg", "-f", "lavfi", "-i", "sine=frequency=440:duration=30", "-y", "/tmp/test-short.wav"],
        capture_output=True,
    )
    with open("/tmp/test-short.wav", "rb") as f:
        response = client.post("/api/v1/upload", files={"file": ("short.wav", f, "audio/wav")})
    assert response.status_code == 400

def test_upload_accepts_valid_audio(client):
    subprocess.run(
        ["ffmpeg", "-f", "lavfi", "-i", "sine=frequency=440:duration=180", "-y", "/tmp/test-valid.wav"],
        capture_output=True,
    )
    with open("/tmp/test-valid.wav", "rb") as f:
        response = client.post("/api/v1/upload", files={"file": ("valid.wav", f, "audio/wav")})
    assert response.status_code in [200, 503]