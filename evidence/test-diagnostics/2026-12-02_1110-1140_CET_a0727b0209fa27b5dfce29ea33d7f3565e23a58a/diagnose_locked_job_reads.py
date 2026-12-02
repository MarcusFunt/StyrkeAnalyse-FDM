from __future__ import annotations

import sys


class LockedJobReadPlugin:
    def pytest_configure(self, config):
        from fdm_strength.run_jobs import JobStore

        original_get = JobStore.get

        def locked_get(store, job_id):
            with store._lock:
                return original_get(store, job_id)

        JobStore.get = locked_get
        print("[DIAG] JobStore.get synchronized with JobStore.put lock", flush=True)


if __name__ == "__main__":
    import pytest

    raise SystemExit(pytest.main(sys.argv[1:], plugins=[LockedJobReadPlugin()]))
