"""Extract planar deposition-layer heights for the idealized flexure replay."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

AXES = {"flat": (2, "depth_mm"), "upright": (0, "length_mm")}
MAX_PLANES = 2500


def _nominal_planes(size, pitch):
    return [
        round(i * pitch, 8) for i in range(1, math.ceil(size / pitch)) if i * pitch < size - 1e-8
    ]


def _gcode_planes(path, size):
    from fdm_strength.toolpath import MAX_TOOLPATH_BYTES, parse_toolpath

    with path.open("rb") as stream:
        toolpath = parse_toolpath(stream.read(MAX_TOOLPATH_BYTES + 1))
    heights = set()
    for move in toolpath.moves:
        if move.kind != "deposition":
            continue
        if abs(move.start.z_mm - move.end.z_mm) > 0.0001:
            raise ValueError(f"{path.name}: nonplanar deposition is not supported")
        heights.add(round(move.end.z_mm, 5))
    if not heights or min(heights) <= 0 or abs(max(heights) - size) > min(0.35, size * 0.08):
        raise ValueError(
            f"{path.name}: printed height does not match the replay; "
            "use a single coupon with a zero bed datum and no raft"
        )
    return sorted(x for x in heights if x < size - 0.00001 and x < max(heights)), (
        toolpath.source_sha256
    )


def make_profiles(geometry, pitch, gcode_paths):
    if not math.isfinite(pitch) or not 0.05 <= pitch <= 1:
        raise ValueError("nominal layer pitch must be 0.05–1 mm")
    items = {}
    for case, (axis, extent_key) in AXES.items():
        size = float(geometry[extent_key])
        if not math.isfinite(size) or size <= 0 or size / pitch > MAX_PLANES + 1:
            raise ValueError("unsupported replay extent or too many layers")
        path = gcode_paths.get(case)
        planes, digest = (
            _gcode_planes(path, size) if path is not None else (_nominal_planes(size, pitch), None)
        )
        items[case] = {
            "axis": axis,
            "extent_mm": size,
            "planes_mm": planes,
            "source": "gcode" if path is not None else "illustrative",
            "source_sha256": digest,
            "nominal_pitch_mm": pitch if path is None else None,
        }
    return validate_profiles({"schema_version": 1, "cases": items}, geometry)


def validate_profiles(payload, geometry):
    if not isinstance(payload, dict) or payload.get("schema_version") != 1:
        raise ValueError("unsupported layer profile schema")
    cases = payload.get("cases")
    if not isinstance(cases, dict) or set(cases) != set(AXES):
        raise ValueError("layer profile must contain flat and upright cases")
    for case, (axis, extent) in AXES.items():
        data = cases[case]
        if (
            not isinstance(data, dict)
            or data.get("axis") != axis
            or data.get("extent_mm") != geometry[extent]
            or data.get("source") not in ("illustrative", "gcode")
        ):
            raise ValueError(f"{case}: layer axes, extent or source do not match the replay")
        planes = data.get("planes_mm")
        if (
            not isinstance(planes, list)
            or len(planes) > MAX_PLANES
            or any(
                type(x) not in (int, float) or not math.isfinite(x) or not 0 < x < geometry[extent]
                for x in planes
            )
            or any(b <= a for a, b in zip(planes, planes[1:]))
        ):
            raise ValueError(f"{case}: invalid layer planes")
    return payload


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--flat-gcode", type=Path)
    parser.add_argument("--upright-gcode", type=Path)
    parser.add_argument("--layer-mm", type=float, default=0.2)
    a = parser.parse_args()
    try:
        g = json.loads(a.replay.read_bytes())["geometry"]
        profile = make_profiles(g, a.layer_mm, {"flat": a.flat_gcode, "upright": a.upright_gcode})
        with a.output.open("x", encoding="utf-8") as handle:
            json.dump(profile, handle, indent=2, allow_nan=False)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    main()
