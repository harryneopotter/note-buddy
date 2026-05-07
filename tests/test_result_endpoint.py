import uuid
import pytest
from src.models.database import create_job

def test_result_returns_404_for_unknown(client):
    response = client.get(f"/api/v1/result/{uuid.uuid4()}")
    assert response.status_code == 404

def test_result_returns_202_for_processing_job(client):
    job = create_job("test.wav", "wav")
    response = client.get(f"/api/v1/result/{job['id']}")
    assert response.status_code == 202