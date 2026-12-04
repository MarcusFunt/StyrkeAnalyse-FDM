"""Reconstruct compatible Orca coupons with VOLCO and run paired CalculiX FEA."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fdm_strength.calculix_flexure import BendingRequest
from fdm_strength.toolpath_flexure import solve_toolpath_pair

VERIFIED_VOLCO_REV = "0ea1398a824a5b67df91a4af3bf8775de10fcfbd"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("flat_gcode", type=Path)
    parser.add_argument("upright_gcode", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--volco-root", type=Path, required=True)
    parser.add_argument("--volco-python", default=sys.executable)
    parser.add_argument("--voxel-pitch", type=float, choices=[0.05, 0.1], default=0.05)
    parser.add_argument("--fe-pitch", type=float, default=0.4)
    parser.add_argument("--ccx", default="ccx")
    args = parser.parse_args()
    root = args.volco_root.resolve()
    try:
        if args.output.exists():
            raise ValueError("choose a fresh output directory")
        request = BendingRequest.model_validate_json(args.request.read_bytes())
        if (request.geometry.length_mm, request.geometry.width_mm, request.geometry.depth_mm) != (
            80,
            10,
            4,
        ):
            raise ValueError("direct Orca mode requires an 80 × 10 × 4 mm coupon")
        head = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "HEAD"],
            capture_output=True,
            check=True,
            text=True,
            timeout=10,
        ).stdout.strip()
        status = subprocess.run(
            ["git", "-C", str(root), "status", "--porcelain"],
            capture_output=True,
            check=True,
            text=True,
            timeout=10,
        ).stdout.strip()
        if head != VERIFIED_VOLCO_REV or status:
            raise ValueError(f"use a clean, separate VOLCO checkout at {VERIFIED_VOLCO_REV}")
        env = {**os.environ, "PYTHONPATH": str(root), "OPENBLAS_NUM_THREADS": "1"}
        adapter = Path(__file__).with_name("reconstruct_volco_coupon.py").resolve()
        pair = {}
        with TemporaryDirectory(prefix="fdm-volco-") as temp:
            for orientation, gcode in (("flat", args.flat_gcode), ("upright", args.upright_gcode)):
                prefix = Path(temp) / orientation
                subprocess.run(
                    [
                        args.volco_python,
                        str(adapter),
                        str(gcode.resolve()),
                        str(prefix),
                        "--orientation",
                        orientation,
                        "--pitch",
                        str(args.voxel_pitch),
                        "--volco-root",
                        str(root),
                    ],
                    env=env,
                    check=True,
                    timeout=600,
                )
                pair[orientation] = gcode, prefix.with_suffix(".npy"), prefix.with_suffix(".json")
            print(
                solve_toolpath_pair(
                    request,
                    args.output,
                    pair,
                    fe_pitch=args.fe_pitch,
                    executable=args.ccx,
                    reconstruction_revision=head,
                    reconstruction_adapter=adapter,
                )
            )
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(2, f"Could not complete the toolpath-based solve: {error}\n")


if __name__ == "__main__":
    main()
