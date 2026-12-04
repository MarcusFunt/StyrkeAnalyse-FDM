"""Experimental paired solver stage. It never uses client-supplied executable paths."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from fdm_strength.provenance import ProvenanceArtifact, StageProvenance
from fdm_strength.stage_contract import load_stage_contract
from fdm_strength.toolpath_job import (
    TOOLPATH_FLEXURE_OPERATION,
    TOOLPATH_FLEXURE_OUTPUT_MEDIA,
    TOOLPATH_FLEXURE_REQUEST_MEDIA,
    parse_toolpath_job,
)

REPLAY_CAP = 24 * 1024 * 1024


def _json_bytes(payload: object) -> bytes:
    return (
        json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    )


def main(
    work_root: Path = Path("/work"),
    lock_path: Path = Path("/app/uv.lock"),
    *,
    solver_wrapper: Path = Path("/app/scripts/solve_orca_toolpath_pair.py"),
    volco_root: Path = Path("/opt/volco"),
    volco_python: str = sys.executable,
    executable: str = "ccx",
) -> int:
    try:
        started = datetime.now(timezone.utc)
        contract = load_stage_contract(work_root)
        lock_digest = hashlib.sha256(lock_path.read_bytes()).hexdigest()
        if (
            contract.schema_version != 2
            or contract.dependency_lock_sha256 != lock_digest
            or contract.operation != TOOLPATH_FLEXURE_OPERATION
            or contract.stage_id != TOOLPATH_FLEXURE_OPERATION
            or set(contract.expected_outputs) != {*TOOLPATH_FLEXURE_OUTPUT_MEDIA, "provenance.json"}
            or len(contract.inputs) != 1
            or contract.inputs[0].name != "request.json"
            or contract.inputs[0].media_type != TOOLPATH_FLEXURE_REQUEST_MEDIA
        ):
            raise ValueError("toolpath stage needs the pinned version 2 pair contract")
        source = (work_root / "in" / "request.json").read_bytes()
        request = parse_toolpath_job(source)
        with TemporaryDirectory(prefix="toolpath-", dir=work_root) as directory:
            root = Path(directory)
            (root / "model.json").write_text(request.material_request_json, encoding="utf-8")
            (root / "flat.gcode").write_bytes(request.flat.original())
            (root / "upright.gcode").write_bytes(request.upright.original())
            output = root / "paired"
            env = {
                **os.environ,
                "TMPDIR": str(root),
                "TEMP": str(root),
                "TMP": str(root),
                "OMP_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "CCX_NPROC_STIFFNESS": "1",
                "CCX_NPROC_EQUATION_SOLVER": "1",
                "CCX_NPROC_RESULTS": "1",
            }
            subprocess.run(
                [
                    sys.executable,
                    str(solver_wrapper),
                    str(root / "model.json"),
                    str(root / "flat.gcode"),
                    str(root / "upright.gcode"),
                    str(output),
                    "--volco-root",
                    str(volco_root),
                    "--volco-python",
                    volco_python,
                    "--voxel-pitch",
                    str(request.voxel_pitch_mm),
                    "--fe-pitch",
                    str(request.fe_pitch_mm),
                    "--ccx",
                    executable,
                ],
                cwd=root,
                env=env,
                timeout=800,
                check=True,
            )
            if (output / "replay.json").stat().st_size > REPLAY_CAP:
                raise ValueError("solver replay exceeds the browser's 24 MiB limit")
            replay = (output / "replay.json").read_bytes()
            summary = json.loads((output / "summary.json").read_bytes())
            solve_manifest = json.loads((output / "manifest.json").read_bytes())
        outputs = {
            "replay.json": replay,
            "result.json": _json_bytes(
                {
                    "schema_version": 1,
                    "run_id": contract.run_id,
                    "result": {
                        "operation": TOOLPATH_FLEXURE_OPERATION,
                        "source_sha256": contract.inputs[0].sha256,
                        "replay_sha256": hashlib.sha256(replay).hexdigest(),
                        "software_manifest": solve_manifest,
                        "summary": summary,
                    },
                }
            ),
        }
        provenance = StageProvenance(
            schema_version=2,
            run_id=contract.run_id,
            stage_id=contract.stage_id,
            operation=contract.operation,
            image_reference=contract.image_reference,
            image_digest=contract.image_digest,
            base_image_reference=contract.base_image_reference,
            dependency_lock_sha256=lock_digest,
            contract_sha256=hashlib.sha256((work_root / "run.json").read_bytes()).hexdigest(),
            entrypoint=contract.entrypoint,
            inputs=tuple(ProvenanceArtifact(**item.model_dump()) for item in contract.inputs),
            outputs=tuple(
                ProvenanceArtifact(
                    name=name,
                    size_bytes=len(body),
                    sha256=hashlib.sha256(body).hexdigest(),
                    media_type=TOOLPATH_FLEXURE_OUTPUT_MEDIA[name],
                )
                for name, body in sorted(outputs.items())
            ),
            git_commit=contract.git_commit,
            git_dirty=contract.git_dirty,
            solver_name=contract.solver_name,
            solver_version=contract.solver_version,
            mpi_ranks=contract.mpi_ranks,
            omp_threads=contract.omp_threads,
            openblas_threads=contract.openblas_threads,
            cpu_count=contract.cpu_count,
            memory_limit_bytes=contract.memory_limit_bytes,
            started_at=started,
            completed_at=datetime.now(timezone.utc),
            runtime_versions={
                "python": platform.python_version(),
                "pydantic": importlib.metadata.version("pydantic"),
                "calculix": summary["calculix_version"],
            },
        )
        for name, body in outputs.items():
            (work_root / "out" / name).write_bytes(body)
        (work_root / "out" / "provenance.json").write_bytes(
            _json_bytes(provenance.model_dump(mode="json"))
        )
        return 0
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        print(f"Toolpath flexure failed: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
