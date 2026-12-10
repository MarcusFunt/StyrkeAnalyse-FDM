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
g++ -std=c++17 -Wall -Wextra -Werror -I"$src" "$src/host_rig.cpp" -o "$tmp/host-rig"
for seed in 3353 6353 86239 4294967295; do
  "$tmp/host-rig" "$seed" > "$tmp/stress-$seed.jsonl"
done
python - "$tmp" <<'PY'
import json
import sys
from pathlib import Path
total = 0
for path in sorted(Path(sys.argv[1]).glob("stress-*.jsonl")):
    before, after = path.read_text().split("@cut\n")
    # USB was disconnected with a deliberately partial outgoing line; the
    # next connection must restart at a complete hello, not its remainder.
    assert "{" in before.rsplit("\n", 1)[-1]
    recovered, randomized = after.split("@phase\n")
    initial = [json.loads(line) for line in before.rsplit("\n", 1)[0].splitlines()]
    frames = [json.loads(line) for line in (recovered + randomized).splitlines()]
    assert frames[0]["type"] == "hello" and frames[0]["motion_enabled"] is False
    assert any(f.get("cmd") == "STATUS" and f["id"] == 42 for f in frames)
    assert not any(f.get("cmd") == "ZERO" and f["id"] == 7 for f in frames)
    assert any(f.get("reason") == "encoder_not_valid" for f in initial)
    assert any(f.get("tx_dropped", 0) > 0 for f in initial)
    assert any(f.get("left_faults", 0) for f in initial)
    assert any(f.get("t_ms", 0) > 4_294_960_000 for f in frames)
    assert any(0 < f.get("t_ms", 0) < 200 for f in frames)
    assert all(f.get("format_faults", 0) == 0 for f in initial + frames)
    total += len(initial) + len(frames)
print(f"Verified {total} complete JSON frames across four 12,000-iteration host stress runs.")
PY
python "$src/check_virtual_fixture.py" "$tmp/host-rig"
g++ -std=c++17 -Wall -Wextra -Werror -I"$src" -DFDM_BENCH_MOTION "$src/bench_motion.cpp" -o "$tmp/bench-motion"
for scenario in normal reverse inverted slip stop command-stop endstop usb encoder timing lease overlong watchdog; do
  "$tmp/bench-motion" "$scenario"
done
