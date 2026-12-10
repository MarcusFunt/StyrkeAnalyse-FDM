"""Exercise the actual firmware with independent virtual sensor clocks."""
import json
import subprocess
import sys


def run(binary, left_hz, right_hz, phase_us, offset=250, outage_ms=0, outage_duration=0, ppm=0):
    commands = [
        "open", f"plant {left_hz} {right_hz} {phase_us} {offset} {outage_ms} {outage_duration} {ppm}",
        "advance 4500", "close",
    ]
    reply = subprocess.run(
        [binary, "interactive"], input="\n".join(commands) + "\n",
        text=True, capture_output=True, check=True, timeout=10,
    )
    frames = [json.loads(line) for line in reply.stdout.splitlines() if line != "@end"]
    assert frames[0]["type"] == "hello" and not frames[0]["motion_enabled"]
    rows = [f for f in frames if f["type"] == "sample"]
    assert rows and all(f["format_faults"] == f["tx_dropped"] == 0 for f in rows)
    return rows


def pairable(rows):
    # This mirrors the shipped 25 ms pairing rule. A separate browser
    # regression exercises actual frontend pairing and CSV export.
    return [
        f for f in rows if f["left_valid"] and f["right_valid"]
        and (f["left_new"] or f["right_new"])
        and abs(f["left_age_ms"] - f["right_age_ms"]) <= 25
    ]


def new_times(rows, channel):
    return [f[f"{channel}_t_ms"] for f in rows if f[f"{channel}_new"]]


def main(binary):
    print("virtual HX711 pairs at 10/10 SPS (phase ms, accepted/eligible):")
    counts = {}
    for phase in range(0, 100, 5):
        rows = run(binary, 10, 10, phase * 1000)
        settled = [f for f in rows if f["t_ms"] >= 600]
        eligible = sum(f["left_new"] or f["right_new"] for f in settled)
        n = len(pairable(settled))
        counts[phase] = n
        print(f"  {phase:2d} ms: {n:3d}/{eligible}")
    assert counts[0] > 30 and counts[20] > 30 and counts[40] == counts[50] == counts[60] == 0
    assert counts[85] > 30
    rows = run(binary, 10, 80, 6000, ppm=1200)
    pairs = pairable(rows)
    assert len(pairs) > 40
    slow, fast = new_times(rows, "left"), new_times(rows, "right")
    assert len(fast) > 6 * len(slow)
    assert set(b - a for a, b in zip(slow, slow[1:])) <= {99, 100, 101}
    assert set(b - a for a, b in zip(fast, fast[1:])) <= {12, 13}
    loaded = [(f["left_raw"] - 120, 90 - f["right_raw"]) for f in pairs]
    force = lambda pair: 9.80665 * (pair[0] / 400 + pair[1] / 500)
    peak = max(range(len(loaded)), key=lambda i: force(loaded[i]))
    assert 43 < force(loaded[peak]) <= 49 and 6 < force(loaded[-1]) < 8
    assert sum(abs(v) for v in loaded[0]) <= 2
    under_load = [x for x in loaded if force(x) > 15]
    assert all(0.70 < (l / 400) / (l / 400 + r / 500) < 0.80 for l, r in under_load)
    dropout = run(binary, 10, 80, 6000, outage_ms=1800, outage_duration=650)
    lost = [f for f in dropout if 2200 <= f["t_ms"] <= 2400]
    assert lost and all(f["left_valid"] and not f["right_valid"] for f in lost)
    assert not pairable(lost)
    assert any(f["right_valid"] for f in dropout if f["t_ms"] >= 2500)
    print(f"mixed-rate peak {force(loaded[peak]):.2f} N, residual {force(loaded[-1]):.2f} N; off-centre load and dropout verified")


if __name__ == "__main__":
    main(sys.argv[1])
