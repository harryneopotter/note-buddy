import uuid
import pytest
from src.models.database import create_job

def test_status_returns_404_for_unknown(client):
    response = client.get(f"/api/v1/status/{uuid.uuid4()}")
    assert response.status_code == 404

def test_status_returns_job_status(client):
    job = create_job("test.wav", "wav")
    response = client.get(f"/api/v1/status/{job['id']}")
    assert response.status_code == 200
    assert response.json()["status"] == "queued"