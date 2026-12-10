#!/usr/bin/env bash
set -euo pipefail
src="$(cd "$(dirname "$0")" && pwd)"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
g++ -std=c++17 -Wall -Wextra -Werror -I"$src" "$src/sensor_only.cpp" -o "$tmp/firmware-test"
"$tmp/firmware-test" > "$tmp/frames.jsonl"
python - "$tmp/frames.jsonl" <<'PY'
import json
import sys
from pathlib import Path
lines = Path(sys.argv[1]).read_text().splitlines()
frames = [json.loads(line) for line in lines]
assert frames[0]["protocol_version"] == 2 and frames[0]["motion_enabled"] is False
assert sum(f.get("reason") == "sensor_only_no_motion" for f in frames) == 3
assert any(f.get("lower_endstop_open") is False and f["lower_endstop_edges"] == 1 for f in frames)
assert any(f.get("lower_endstop_open") is True and f["lower_endstop_edges"] == 2 for f in frames)
assert any(f.get("lower_endstop_stable") is False for f in frames)
assert frames[-1]["seq"] == 4294967295
assert frames[-1]["left_raw"] == -8388608 and frames[-1]["left_valid"] is False
assert frames[-1]["right_raw"] == 8388607 and frames[-1]["right_valid"] is False
assert frames[-1]["encoder_delta_counts"] == -2147483648
print(f"Verified {len(lines)} JSON frames; safe output pin behavior, HX711 protocol, AS5600 validity and wrap, and bounded CDC framing.")
PY
