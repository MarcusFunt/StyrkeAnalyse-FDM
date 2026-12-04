"""Opt-in Docker canary for paired G-code. No personal coupons or lab data needed."""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
from pathlib import Path

import pytest

from fdm_strength.runner_service import RunInputFile, RunService, RunSubmission
from fdm_strength.toolpath_job import (
    TOOLPATH_FLEXURE_OPERATION,
    TOOLPATH_FLEXURE_OUTPUT_MEDIA,
    TOOLPATH_FLEXURE_REQUEST_MEDIA,
)


def coupon_gcode(*, length: int, layers: int, area_mm2: float, along_x: bool) -> bytes:
    """Generate an intentionally simple dense straight-road coupon for plumbing QA."""
    width = 10
    lines = [
        f"EXCLUDE_OBJECT_DEFINE NAME=coupon CENTER={length / 2},5 "
        f"POLYGON=[[0,0],[{length},0],[{length},{width}],[0,{width}]]",
        "G90",
        "M83",
        "EXCLUDE_OBJECT_START NAME=coupon",
        ";TYPE:Internal solid infill",
    ]
    along, across = (length, width) if along_x else (width, length)
    count = round(across / 0.4)
    e = (along - 0.4) * area_mm2 / (math.pi * (1.75 / 2) ** 2)
    for layer in range(1, layers + 1):
        for i in range(count):
            offset = (i + 0.5) * across / count
            a, b = (0.2, along - 0.2) if i % 2 == 0 else (along - 0.2, 0.2)
            x1, y1, x2, y2 = (a, offset, b, offset) if along_x else (offset, a, offset, b)
            lines.append(f"G0 X{x1:.5f} Y{y1:.5f} Z{layer * 0.2:.2f}")
            lines.append(f"G1 X{x2:.5f} Y{y2:.5f} E{e:.8f}")
    lines.append("EXCLUDE_OBJECT_END NAME=coupon")
    return ("\n".join(lines) + "\n").encode()


def packet(name: str, data: bytes) -> dict[str, str]:
    return {
        "filename": name,
        "sha256": hashlib.sha256(data).hexdigest(),
        "content_base64": base64.b64encode(data).decode("ascii"),
    }


def test_real_docker_stage_returns_a_bound_paired_replay(tmp_path):
    image = os.environ.get("FDM_TOOLPATH_FLEXURE_TEST_IMAGE")
    if not image:
        pytest.skip("set FDM_TOOLPATH_FLEXURE_TEST_IMAGE to run the Docker solver canary")
    repo = Path(__file__).resolve().parents[1]
    model = (repo / "examples/calculix-flexure/synthetic.json").read_text(encoding="utf-8")
    request = {
        "schema_version": 1,
        "flat": packet(
            "synthetic-flat.gcode", coupon_gcode(length=80, layers=20, area_mm2=0.075, along_x=True)
        ),
        "upright": packet(
            "synthetic-upright.gcode",
            coupon_gcode(length=4, layers=400, area_mm2=0.070, along_x=False),
        ),
        "material_request_json": model,
        "voxel_pitch_mm": 0.1,
        "fe_pitch_mm": 0.5,
    }
    source = json.dumps(request).encode()
    submission = RunSubmission(
        operation=TOOLPATH_FLEXURE_OPERATION,
        input_file=RunInputFile(
            **packet("paired-gcode.json", source), media_type=TOOLPATH_FLEXURE_REQUEST_MEDIA
        ),
        parameters={},
    )
    service = RunService(tmp_path)
    run, result = service.submit(submission, image_reference=image)
    assert run.status == "succeeded", run.error
    assert result is not None
    assert result["summary"]["failure_prediction"] is None
    for direction in ("flat", "upright"):
        case = result["summary"]["cases"][direction]
        assert case["reference_force_n"] > 0
        assert case["geometry_evidence"]["gcode_sha256"] == request[direction]["sha256"]
    media = {item.media_type for item in run.stages[0].output_artifacts}
    assert media == {
        *TOOLPATH_FLEXURE_OUTPUT_MEDIA.values(),
        "application/vnd.styrkeanalyse.stage-provenance+json",
    }
    assert any(item.sha256 == result["replay_sha256"] for item in run.output_artifacts)
