"""Create and replay portable flexural evidence bundles independently of the runner."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from fdm_strength import analytical, flexure
from fdm_strength.flexure import MAX_SOURCE_BYTES, canonical_json, reduce_flexure

FILES = ("source.csv", "parameters.json", "result.json")


def _fingerprints(files: dict[str, bytes]) -> dict:
    return {
        name: {"sha256": hashlib.sha256(content).hexdigest(), "bytes": len(content)}
        for name, content in files.items()
    }


def create_bundle(source: bytes, parameters_bytes: bytes, output_root: Path) -> Path:
    result = reduce_flexure(source, json.loads(parameters_bytes))
    files = {
        "source.csv": source,
        "parameters.json": parameters_bytes,
        "result.json": canonical_json(result),
    }
    manifest = {
        "schema_version": 1,
        "processing_id": result["processing_id"],
        "reducer_version": result["reducer_version"],
        "reducer_sources": _fingerprints(
            {
                "flexure.py": Path(flexure.__file__).read_bytes(),
                "analytical.py": Path(analytical.__file__).read_bytes(),
            }
        ),
        "files": _fingerprints(files),
    }
    output_root.mkdir(parents=True, exist_ok=True)
    target = output_root / result["processing_id"]
    if not target.exists():
        with TemporaryDirectory(prefix=".flexure-", dir=output_root) as temporary:
            staging = Path(temporary) / "bundle"
            staging.mkdir()
            for name, content in (*files.items(), ("manifest.json", canonical_json(manifest))):
                with (staging / name).open("xb") as handle:
                    handle.write(content)
                    handle.flush()
                    os.fsync(handle.fileno())
            try:
                staging.rename(target)
            except OSError:
                if not target.is_dir():
                    raise
    replay_bundle(target)
    if (target / "parameters.json").read_bytes() != parameters_bytes:
        raise ValueError(
            "this processing ID is already archived with different original metadata bytes; "
            "use a separate output directory to preserve both originals"
        )
    return target


def read_bundle(directory: Path) -> tuple[bytes, dict, dict]:
    manifest = json.loads((directory / "manifest.json").read_bytes())
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise ValueError("unsupported flexure manifest schema")
    with (directory / "source.csv").open("rb") as file:
        source = file.read(MAX_SOURCE_BYTES + 1)
    if len(source) > MAX_SOURCE_BYTES:
        raise ValueError("archived source exceeds the flexure byte limit")
    files = {
        name: source if name == "source.csv" else (directory / name).read_bytes() for name in FILES
    }
    if _fingerprints(files) != manifest.get("files"):
        raise ValueError("flexure bundle SHA-256 or size mismatch")
    parameters = json.loads(files["parameters.json"])
    result = json.loads(files["result.json"])
    if not isinstance(result, dict) or any(
        manifest.get(field) != result.get(field) for field in ("processing_id", "reducer_version")
    ):
        raise ValueError("flexure manifest does not identify its archived result")
    return source, parameters, result


def replay_bundle(directory: Path) -> dict:
    source, parameters, result = read_bundle(directory)
    if result["reducer_version"] != flexure.REDUCER_VERSION:
        raise ValueError(
            f"bundle requires reducer {result['reducer_version']}; "
            f"installed reducer is {flexure.REDUCER_VERSION}. "
            "Use the recorded revision for replay or reduce the archived inputs into a new bundle."
        )
    replay = reduce_flexure(source, parameters)
    if canonical_json(result) != canonical_json(replay):
        raise ValueError("flexure scientific replay differs from the archived result")
    return replay
