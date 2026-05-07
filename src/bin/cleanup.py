#!/usr/bin/env python3
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
from src.services.storage import cleanup_old_jobs

if __name__ == "__main__":
    deleted = cleanup_old_jobs()
    print(f"Cleanup complete: {deleted} job(s) removed")