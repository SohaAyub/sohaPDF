#!/usr/bin/env python3
"""
cleanup_job.py
--------------
Standalone script that deletes uploaded and converted files older than
FILE_RETENTION_MINUTES (default 60 minutes).

Can be run:
  - As a cron job:  */15 * * * * python /app/cleanup_job.py
  - Via Docker:     add to supervisord / a sidecar container

It does NOT touch the database; conversion records are kept for history.
To also purge old DB records, extend the `purge_db_records` function below.
"""

import os
import time
import logging
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [cleanup] %(levelname)s %(message)s",
)
log = logging.getLogger(__name__)


def purge_old_files(directory: str, max_age_seconds: int) -> int:
    """
    Delete files in `directory` whose mtime is older than `max_age_seconds`.
    Returns the number of files deleted.
    """
    deleted = 0
    path = Path(directory)
    if not path.is_dir():
        log.warning("Directory does not exist, skipping: %s", directory)
        return 0

    cutoff = time.time() - max_age_seconds
    for f in path.iterdir():
        if f.is_file() and f.stat().st_mtime < cutoff:
            try:
                f.unlink()
                log.info("Deleted stale file: %s", f.name)
                deleted += 1
            except OSError as exc:
                log.error("Failed to delete %s: %s", f, exc)
    return deleted


def main():
    retention_minutes = int(os.environ.get("FILE_RETENTION_MINUTES", 60))
    max_age_seconds = retention_minutes * 60

    upload_folder = os.path.abspath(os.environ.get("UPLOAD_FOLDER", "uploads"))
    converted_folder = os.path.abspath(os.environ.get("CONVERTED_FOLDER", "converted"))

    log.info(
        "Starting cleanup — retaining files younger than %d minutes", retention_minutes
    )

    n1 = purge_old_files(upload_folder, max_age_seconds)
    n2 = purge_old_files(converted_folder, max_age_seconds)

    log.info("Cleanup complete — removed %d upload(s), %d converted file(s)", n1, n2)


if __name__ == "__main__":
    main()
