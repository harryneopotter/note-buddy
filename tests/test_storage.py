import os
import pytest
from src.services.storage import ensure_temp_dir, cleanup_job, cleanup_old_jobs
import uuid

def test_ensure_temp_dir():
    job_id = str(uuid.uuid4())
    path = ensure_temp_dir(job_id)
    assert os.path.exists(path)
    assert job_id in path
    cleanup_job(job_id)

def test_cleanup_job():
    job_id = str(uuid.uuid4())
    ensure_temp_dir(job_id)
    test_file = os.path.join(ensure_temp_dir(job_id), "test.txt")
    with open(test_file, "w") as f:
        f.write("test")
    assert os.path.exists(test_file)
    cleanup_job(job_id)
    assert not os.path.exists(os.path.join("/tmp/ctae", job_id))

def test_cleanup_old_jobs():
    import time
    old_job = str(uuid.uuid4())
    ensure_temp_dir(old_job)
    os.utime(os.path.join("/tmp/ctae", old_job), (time.time() - 100000, time.time() - 100000))
    deleted = cleanup_old_jobs(max_age_hours=1)
    assert deleted >= 1