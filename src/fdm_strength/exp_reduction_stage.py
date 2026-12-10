"""CLI entrypoint for the pinned experimental-reduction runtime image."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

from fdm_strength.experimental_reduction import analyze_uploaded_csv, reduce_campaign_workspace
from fdm_strength.flexure import reduce_flexure
from fdm_strength.flexure_trends import analyze_flexure_trends
from fdm_strength.provenance import ProvenanceArtifact, StageProvenance
from fdm_strength.rig_capture_import import RIG_CAPTURE_NAME
from fdm_strength.stage_contract import load_stage_contract


def main(work_root: Path = Path("/work"), lock_path: Path = Path("/app/uv.lock")) -> int:
    try:
        started_at = datetime.now(timezone.utc)
        contract = load_stage_contract(work_root)
        inputs = {
            item.name: (work_root / "in" / item.name).read_bytes() for item in contract.inputs
        }
        if contract.operation == "tensile":
            source = inputs.get("source.csv")
            if source is None:
                raise ValueError("tensile stage requires source.csv")
            result = analyze_uploaded_csv(source, contract.parameters)
        elif contract.operation == "flexural":
            source = inputs.get("source.csv")
            if source is None:
                raise ValueError("flexural stage requires source.csv")
            parameters = dict(contract.parameters)
            parameters.pop("_source_filename", None)
            result = reduce_flexure(
                source, parameters, verified_rig_capture=RIG_CAPTURE_NAME in inputs
            )
        elif contract.operation == "flexure-trends":
            request_source = inputs.get("request.json")
            upstream_source = inputs.get("upstream-results.json")
            if request_source is None or upstream_source is None:
                raise ValueError(
                    "flexure-trends stage requires request.json and upstream-results.json"
                )
            try:
                request_payload = json.loads(request_source)
                upstream_payload = json.loads(upstream_source)
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError("flexure-trends inputs must be valid UTF-8 JSON") from error
            if not isinstance(request_payload, dict) or not isinstance(upstream_payload, dict):
                raise ValueError("flexure-trends inputs must be JSON objects")
            parameters = {
                key: value
                for key, value in contract.parameters.items()
                if key != "_source_filename"
            }
            if request_payload != parameters:
                raise ValueError("trend request input does not match the immutable Run parameters")
            result = analyze_flexure_trends(request_payload, upstream_payload)
        elif contract.operation == "campaign":
            source = inputs.get("workspace.json")
            upstream_source = inputs.get("upstream-results.json")
            if source is None or upstream_source is None:
                raise ValueError("campaign stage requires workspace.json and upstream-results.json")
            try:
                payload = json.loads(source)
                upstream_payload = json.loads(upstream_source)
            except (UnicodeDecodeError, json.JSONDecodeError) as error:
                raise ValueError("campaign inputs must be valid UTF-8 JSON") from error
            if not isinstance(payload, dict):
                raise ValueError("campaign workspace input must be a JSON object")
            if (
                not isinstance(upstream_payload, dict)
                or upstream_payload.get("schema_version") != 1
                or not isinstance(upstream_payload.get("runs"), dict)
            ):
                raise ValueError("campaign upstream result manifest is invalid")
            upstream_results: dict[str, dict[str, object]] = {}
            for run_id, entry in upstream_payload["runs"].items():
                if (
                    not isinstance(run_id, str)
                    or not isinstance(entry, dict)
                    or not isinstance(entry.get("result_artifact_sha256"), str)
                    or not isinstance(entry.get("specimen_reduction"), dict)
                ):
                    raise ValueError("campaign upstream result manifest contains an invalid entry")
                upstream_results[run_id] = {"specimen_reduction": entry["specimen_reduction"]}
            result = reduce_campaign_workspace(payload, upstream_results)
        else:  # pragma: no cover - the stage registry prevents this
            raise ValueError(f"unsupported experimental-reduction operation {contract.operation}")

        output_bytes = (
            json.dumps(
                {"schema_version": 1, "run_id": contract.run_id, "result": result},
                ensure_ascii=False,
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            + b"\n"
        )
        outputs = {
            "result.json": output_bytes,
        }
        if set(contract.expected_outputs) != {"result.json", "provenance.json"}:
            raise ValueError(
                "experimental-reduction stage requires result.json and provenance.json outputs"
            )
        if contract.schema_version == 2:
            lock_bytes = lock_path.read_bytes()
            lock_digest = hashlib.sha256(lock_bytes).hexdigest()
            if lock_digest != contract.dependency_lock_sha256:
                raise ValueError("stage dependency lock does not match the immutable contract")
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
                inputs=tuple(
                    ProvenanceArtifact(
                        name=item.name,
                        sha256=item.sha256,
                        size_bytes=item.size_bytes,
                        media_type=item.media_type,
                    )
                    for item in contract.inputs
                ),
                outputs=(
                    ProvenanceArtifact(
                        name="result.json",
                        sha256=hashlib.sha256(output_bytes).hexdigest(),
                        size_bytes=len(output_bytes),
                        media_type="application/vnd.styrkeanalyse.experimental-reduction+json",
                    ),
                ),
                git_commit=contract.git_commit,
                git_dirty=contract.git_dirty,
                solver_name=contract.solver_name,
                solver_version=contract.solver_version,
                mesh_sha256=contract.mesh_sha256,
                mesh_parameters=contract.mesh_parameters,
                material_profile_id=contract.material_profile_id,
                material_profile_sha256=contract.material_profile_sha256,
                boundary_condition_set_id=contract.boundary_condition_set_id,
                boundary_condition_set_sha256=contract.boundary_condition_set_sha256,
                mpi_ranks=contract.mpi_ranks,
                omp_threads=contract.omp_threads,
                openblas_threads=contract.openblas_threads,
                cpu_count=contract.cpu_count,
                memory_limit_bytes=contract.memory_limit_bytes,
                started_at=started_at,
                completed_at=datetime.now(timezone.utc),
                runtime_versions={
                    "python": platform.python_version(),
                    "pydantic": importlib.metadata.version("pydantic"),
                    "numpy": importlib.metadata.version("numpy"),
                    "scipy": importlib.metadata.version("scipy"),
                },
            ).model_dump(mode="json")
        else:
            provenance = {
                "schema_version": 1,
                "run_id": contract.run_id,
                "stage_id": contract.stage_id,
                "operation": contract.operation,
                "inputs": [
                    {
                        "name": item.name,
                        "sha256": item.sha256,
                        "size_bytes": item.size_bytes,
                    }
                    for item in contract.inputs
                ],
                "outputs": [
                    {
                        "name": name,
                        "sha256": hashlib.sha256(content).hexdigest(),
                        "size_bytes": len(content),
                    }
                    for name, content in outputs.items()
                ],
            }
        outputs["provenance.json"] = (
            json.dumps(
                provenance,
                ensure_ascii=False,
                allow_nan=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode("utf-8")
            + b"\n"
        )
        for name, content in outputs.items():
            (work_root / "out" / name).write_bytes(content)
        return 0
    except (OSError, TypeError, ValueError, ArithmeticError) as error:
        print(f"experimental-reduction failed: {error}", file=sys.stderr, flush=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
