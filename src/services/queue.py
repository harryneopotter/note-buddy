import redis
from src.config import REDIS_URL
from src.services.errors import QueueError


def get_redis_connection():
    """Get Redis connection."""
    try:
        return redis.from_url(REDIS_URL, decode_responses=True)
    except Exception as e:
        raise QueueError(f"Failed to connect to Redis: {e}")


def enqueue_job(job_id: str) -> bool:
    """Enqueue a job in the RQ queue."""
    try:
        from rq import Queue
        conn = get_redis_connection()
        q = Queue("ctae", connection=conn)
        q.enqueue("src.worker.process_job", job_id, job_id=job_id)
        return True
    except Exception as e:
        raise QueueError(f"Failed to enqueue job: {e}")


def get_queue_status() -> dict:
    """Get job counts by status."""
    try:
        from rq import Queue
        conn = get_redis_connection()
        q = Queue("ctae", connection=conn)
        counts = {
            "queued": len(q),
            "started": 0,
            "finished": 0,
            "failed": 0,
        }
        from rq import Worker
        workers = Worker.all(connection=conn)
        for w in workers:
            if w.get_current_job_id():
                counts["started"] += 1
        return counts
    except Exception as e:
        return {"queued": 0, "started": 0, "finished": 0, "failed": 0, "error": str(e)}
