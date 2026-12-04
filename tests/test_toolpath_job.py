import base64
import hashlib
import json

import pytest

from fdm_strength.runner_service import _validate_toolpath_result
from fdm_strength.toolpath_job import (
    TOOLPATH_FLEXURE_OPERATION,
    parse_toolpath_job,
)


def sha(value):
    return hashlib.sha256(value).hexdigest()


def pair_request():
    def sealed(direction):
        data = direction.encode()
        return dict(
            filename=f"{direction}.gcode",
            sha256=sha(data),
            content_base64=base64.b64encode(data).decode(),
        )

    return dict(
        schema_version=1,
        flat=sealed("flat"),
        upright=sealed("upright"),
        material_request_json="{}",
        voxel_pitch_mm=0.05,
        fe_pitch_mm=0.4,
    )


@pytest.mark.parametrize(
    ("case", "field", "value", "match"),
    [
        ("flat", "filename", "../flat.gcode", "safe display name"),
        ("flat", "content_base64", "%%%%", "valid base64"),
        ("upright", "sha256", "0" * 64, "declared SHA-256"),
    ],
)
def test_envelope_rejects_bad_original_bytes(case, field, value, match):
    data = pair_request()
    data[case][field] = value
    with pytest.raises(ValueError, match=match):
        parse_toolpath_job(json.dumps(data).encode())


def test_cannot_compare_identical_files():
    data = pair_request()
    data["upright"] = data["flat"]
    with pytest.raises(ValueError, match="different flat and upright"):
        parse_toolpath_job(json.dumps(data).encode())


def test_replay_result_is_bound_to_both_sources_and_never_exposes_failure():
    source_dict = pair_request()
    source = json.dumps(source_dict).encode()
    mode = "toolpath_occupancy"
    output = json.dumps(
        {
            "schema_version": 1,
            "geometry_mode": mode,
            "cases": {direction: {"reference_force_n": 10} for direction in ("flat", "upright")},
        }
    ).encode()
    summary = {
        "geometry_mode": mode,
        "failure_prediction": None,
        "status": "simulation_only_not_material_validated",
        "cases": {
            direction: {
                "reference_force_n": 10,
                "geometry_evidence": {
                    "gcode_sha256": source_dict[direction]["sha256"],
                    "voxel_mm": 0.05,
                    "fe_cell_edges_mm": 0.4,
                },
            }
            for direction in ("flat", "upright")
        },
    }
    result = {
        "operation": TOOLPATH_FLEXURE_OPERATION,
        "source_sha256": sha(source),
        "replay_sha256": sha(output),
        "summary": summary,
    }
    _validate_toolpath_result(result, source, {"replay.json": output})
    for key in ("source_sha256", "replay_sha256"):
        with pytest.raises(ValueError, match="paired request and replay"):
            _validate_toolpath_result({**result, key: "0" * 64}, source, {"replay.json": output})
    summary["failure_prediction"] = 25
    with pytest.raises(ValueError, match="unsupported model"):
        _validate_toolpath_result(result, source, {"replay.json": output})


def test_expensive_toolpath_job_keeps_measurement_worker_available(tmp_path, monkeypatch):
    from pathlib import Path
    from threading import Event

    from fdm_strength.runner_service import RunInputFile, RunService, RunSubmission
    from fdm_strength.toolpath_job import TOOLPATH_FLEXURE_REQUEST_MEDIA

    project = Path(__file__).parents[1]
    fixture = project / "examples/flexure"
    curve = (fixture / "golden.csv").read_bytes()
    parameters = json.loads((fixture / "golden.json").read_bytes())
    service = RunService(tmp_path)
    simulation_started, measurements_started, release = (Event(), Event(), Event())

    def worker(job_id):
        if service.read_job(job_id).operation == TOOLPATH_FLEXURE_OPERATION:
            simulation_started.set()
            release.wait(5)
        else:
            measurements_started.set()

    monkeypatch.setattr(service, "_execute_job", worker)

    def packet(name, media, content):
        return RunInputFile(
            filename=name,
            media_type=media,
            sha256=sha(content),
            content_base64=base64.b64encode(content).decode(),
        )

    try:
        job = RunSubmission(
            operation=TOOLPATH_FLEXURE_OPERATION,
            parameters={},
            input_file=packet(
                "job.json", TOOLPATH_FLEXURE_REQUEST_MEDIA, json.dumps(pair_request()).encode()
            ),
        )
        service.enqueue(job)
        assert simulation_started.wait(2)
        service.enqueue(
            RunSubmission(
                operation="flexural",
                parameters=parameters,
                input_file=packet("golden.csv", "text/csv", curve),
            )
        )
        assert measurements_started.wait(2)
    finally:
        release.set()
        service.toolpath_job_pool.shutdown(wait=True)
        service.job_pool.shutdown(wait=True)
