"""Verify generated V4.1 capture files with the repository's force-only importer."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from fdm_strength.rig_capture_import import verify_rig_capture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    args = parser.parse_args()
    root = args.run_directory
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    folders = sorted((root / "captures").iterdir())
    if not folders or len(folders) != len(manifest.get("captures", manifest.get("cases", []))):
        raise ValueError("Missing or unexpected capture directories")
    for folder in folders:
        name = folder.name
        original = (folder / f"{name}.json").read_bytes()
        source = (folder / f"{name}_strict_preview.csv").read_bytes()
        params = json.loads((folder / f"{name}_suggested_import_metadata.json").read_text(encoding="utf-8"))
        verify_rig_capture(original, hashlib.sha256(original).hexdigest(), source, params)
    print(f"PASS: {len(folders)} synthetic captures accepted by force-only verification")


if __name__ == "__main__":
    main()
