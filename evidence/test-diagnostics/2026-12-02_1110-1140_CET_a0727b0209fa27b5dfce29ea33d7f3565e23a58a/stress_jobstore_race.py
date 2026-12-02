from __future__ import annotations

import collections
import shutil
import tempfile
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from fdm_strength.run_jobs import JobStore, RunJob


def run_case(label: str, *, lock_reads: bool) -> None:
    root = Path(tempfile.mkdtemp(prefix="r4-jobstore-race-", dir=tempfile.gettempdir()))
    store = JobStore(root)
    now = datetime.now(timezone.utc)
    job = RunJob(
        id=str(uuid.uuid4()),
        operation="tensile",
        status="queued",
        created_at=now,
        updated_at=now,
    )
    store.put(job)
    original_get = JobStore.get
    if lock_reads:
        def locked_get(instance, job_id):
            with instance._lock:
                return original_get(instance, job_id)
        JobStore.get = locked_get

    error_counts = collections.Counter()
    error_samples = []
    barrier = threading.Barrier(5)
    reader_iterations = 12_500
    writer_iterations = 2_000

    def reader():
        barrier.wait()
        successes = 0
        for _ in range(reader_iterations):
            try:
                assert store.get(job.id).id == job.id
                successes += 1
            except Exception as error:
                cause = error.__cause__ or error
                error_counts[("read", type(cause).__name__)] += 1
                if len(error_samples) < 8:
                    error_samples.append(f"read {type(error).__name__}: {error!r}; cause={cause!r}")
        return successes

    def writer():
        barrier.wait()
        successes = 0
        for _ in range(writer_iterations):
            try:
                store.put(job)
                successes += 1
            except Exception as error:
                cause = error.__cause__ or error
                error_counts[("write", type(cause).__name__)] += 1
                if len(error_samples) < 8:
                    error_samples.append(f"write {type(error).__name__}: {error!r}; cause={cause!r}")
        return successes

    started = time.monotonic()
    try:
        with ThreadPoolExecutor(max_workers=5) as pool:
            futures = [pool.submit(reader) for _ in range(4)]
            futures.append(pool.submit(writer))
            results = [future.result() for future in futures]
        elapsed = time.monotonic() - started
        print(
            f"{label}: locked_reads={lock_reads}, reads={sum(results[:4])}/50000, "
            f"writes={results[4]}/2000, errors={dict(error_counts)}, elapsed={elapsed:.2f}s",
            flush=True,
        )
        for sample in error_samples:
            print(f"  {sample}", flush=True)
    finally:
        JobStore.get = original_get
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    print(f"temp_root={tempfile.gettempdir()}", flush=True)
    for index in range(3):
        run_case(f"unlocked-{index + 1}", lock_reads=False)
    for index in range(3):
        run_case(f"locked-{index + 1}", lock_reads=True)
