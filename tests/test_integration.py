import pytest
import subprocess
import uuid
from src.models.database import init_db, create_job, get_job, update_job_status, get_connection

# This test requires real Redis and Ollama running
# Mark with pytest.mark.integration and skip if not available

def test_worker_can_import():
    """Verify worker module can be imported without errors."""
    from src import worker
    assert hasattr(worker, 'process_job')

def test_database_full_flow(tmp_path):
    """Test complete database flow."""
    db = str(tmp_path / "test.db")
    init_db(db)

    job = create_job("test.wav", "wav", db_path=db)
    assert job["status"] == "queued"

    j = get_job(job["id"], db_path=db)
    assert j is not None
    assert j["status"] == "queued"

    update_job_status(job["id"], "PROCESSING", db_path=db)
    j = get_job(job["id"], db_path=db)
    assert j["status"] == "PROCESSING"

def test_job_status_transitions(tmp_path):
    """Test job goes through all status transitions."""
    db = str(tmp_path / "test.db")
    init_db(db)

    job = create_job("test.wav", "wav", db_path=db)
    job_id = job["id"]

    update_job_status(job_id, "PROCESSING", db_path=db)
    j = get_job(job_id, db_path=db)
    assert j["status"] == "PROCESSING"

    update_job_status(job_id, "COMPLETED", db_path=db)
    j = get_job(job_id, db_path=db)
    assert j["status"] == "COMPLETED"

def test_queue_health_check():
    """Test Redis queue is accessible."""
    from src.services.queue import get_queue_status
    status = get_queue_status()
    assert "queued" in status
    assert "started" in status