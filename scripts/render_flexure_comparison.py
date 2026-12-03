"""Export an annotated two-case CalculiX comparison MP4 using Blender and FFmpeg."""

from __future__ import annotations

import argparse
import json
import math
import os
import runpy
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

ORIENTATIONS = ("flat", "upright")
MODES = ("equal-deflection", "equal-force")
WIDTH, HEIGHT = 1280, 720
BG = "#101923"
CARD = "#162535"
BORDER = "#314757"
INK = "#F0F6FF"
SUBTLE = "#A5BACB"
FLAT = "#74DBC9"
UPRIGHT = "#FFCC80"


def case_fractions(mode, factor, reference_forces):
    """Scale reference solutions without changing either comparison's control variable."""
    if mode not in MODES or not math.isfinite(factor) or not 0 <= factor <= 1:
        raise ValueError("invalid load control mode or film fraction")
    values = {case: float(reference_forces[case]) for case in ORIENTATIONS}
    if not all(math.isfinite(x) and x > 0 for x in values.values()):
        raise ValueError("reference forces must be finite and positive")
    limit = min(values.values())
    return {
        case: factor if mode == "equal-deflection" else factor * limit / value
        for case, value in values.items()
    }


def timeline(modes, fps):
    """Two elastic load/hold/unload chapters with identical easing and timing."""
    if type(fps) is not int or not 12 <= fps <= 30 or not modes:
        raise ValueError("film fps must be between 12 and 30 and at least one mode is required")
    if any(m not in MODES for m in modes):
        raise ValueError("invalid comparison mode")
    n = round(fps * 1.4)
    ramp = [(i / n) ** 2 * (3 - 2 * i / n) for i in range(1, n + 1)]
    structure = [
        ("READY", [0.0] * round(fps * 0.65)),
        ("LOADING", ramp),
        ("HOLD", [1.0] * fps),
        ("UNLOADING", list(reversed([0.0, *ramp[:-1]]))),
        ("UNLOADED", [0.0] * round(fps * 0.55)),
    ]
    return [
        {"mode": mode, "phase": phase, "factor": factor}
        for mode in modes
        for phase, factors in structure
        for factor in factors
    ]


def legend_limit(maximum):
    if not math.isfinite(maximum) or maximum < 0:
        raise ValueError("stress maximum must be finite and nonnegative")
    if maximum == 0:
        return 1
    step = 10 ** math.floor(math.log10(maximum))
    return math.ceil(maximum / step) * step


def _font(size, bold=False):
    for path in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
        if bold
        else "/System/Library/Fonts/Supplemental/Arial.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def _srgb(color):
    return tuple(
        round(255 * (12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055))
        for x in color[:3]
    )


def _gradient(draw, start, end, colors):
    x0, y0 = start
    x1, y1 = end
    for x in range(x0, x1 + 1):
        p = (x - x0) * 2 / (x1 - x0)
        index = min(int(p), 1)
        f = p - index
        rgba = [(1 - f) * a + f * b for a, b in zip(colors[index], colors[index + 1], strict=True)]
        draw.line((x, y0, x, y1), fill=_srgb(rgba))


def compose_frame(
    sample,
    image_paths,
    reference,
    forces,
    limit,
    colors,
    motion_scale,
    label,
    chapter,
    layers,
    show_stress_map,
):
    """Compose the data and two exact fraction-matched Blender images."""
    image = Image.new("RGB", (WIDTH, HEIGHT), BG)
    draw = ImageDraw.Draw(image)
    draw.text((40, 24), "STYRKEANALYSE FDM   /   CALCULIX", fill=FLAT, font=_font(17, True))
    draw.text((38, 48), "Three-point bending", fill=INK, font=_font(42, True))
    draw.text((42, 105), label, fill=SUBTLE, font=_font(16))

    mode = sample["mode"]
    fractions = case_fractions(mode, sample["factor"], forces)
    draw.rounded_rectangle((900, 34, 1240, 83), radius=13, fill=CARD, outline=BORDER, width=2)
    draw.text(
        (920, 48),
        "EQUAL DISPLACEMENT" if mode == "equal-deflection" else "EQUAL FORCE",
        fill=INK,
        font=_font(21, True),
    )
    draw.text(
        (1240, 103),
        f"{chapter}   /   {sample['phase']}",
        fill=SUBTLE,
        font=_font(16, True),
        anchor="ra",
    )
    for case, start, color in zip(ORIENTATIONS, (40, 648), (FLAT, UPRIGHT), strict=True):
        draw.rounded_rectangle(
            (start, 146, start + 592, 515), radius=14, fill=CARD, outline=BORDER, width=2
        )
        draw.text((start + 23, 164), f"{case.upper()} PRINT", fill=color, font=_font(22, True))
        draw.text(
            (start + 23, 199),
            "Build layers along the bar" if case == "flat" else "Build layers across the bar",
            fill=SUBTLE,
            font=_font(16),
        )
        with Image.open(image_paths[case]) as base:
            source = base.convert("RGBA")
            rig = source.resize((544, 222), Image.Resampling.LANCZOS)
            image.paste(rig, (start + 24, 225), rig.getchannel("A"))
            # The normal view cannot resolve every 0.2 mm layer on a phone.
            # Magnify a patch of the very same rendered frame, away from the nose.
            detail = source.crop((262, 173, 452, 214)).resize((240, 52), Image.Resampling.LANCZOS)
            draw.rectangle((start + 328, 392, start + 569, 445), fill=BG, outline=BORDER)
            image.paste(detail, (start + 329, 393), detail.getchannel("A"))
            draw.text((start + 24, 409), "LAYER DETAIL  /  2.5×", fill=SUBTLE, font=_font(14, True))
        force = fractions[case] * forces[case]
        delta = fractions[case] * reference
        draw.line((start + 23, 451, start + 569, 451), fill=BORDER, width=1)
        draw.text((start + 24, 465), f"{delta:.3f} mm", fill=INK, font=_font(28, True))
        draw.text(
            (start + 570, 465), f"{force:.2f} N", fill=color, font=_font(28, True), anchor="ra"
        )
        draw.text((start + 24, 495), "MIDSPAN DEFLECTION", fill=SUBTLE, font=_font(11, True))
        draw.text(
            (start + 570, 495), "PREDICTED FORCE", fill=SUBTLE, font=_font(11, True), anchor="ra"
        )

    if show_stress_map:
        draw.text((42, 541), "LONGITUDINAL STRESS  /  MPa", fill=INK, font=_font(17, True))
        _gradient(draw, (42, 573), (492, 591), colors)
        draw.text((42, 599), f"−{limit:g}  Compression", fill=SUBTLE, font=_font(16))
        draw.text((267, 599), "0", fill=SUBTLE, font=_font(16), anchor="ma")
        draw.text((492, 599), f"+{limit:g}  Tension", fill=SUBTLE, font=_font(16), anchor="ra")
    else:
        draw.text((42, 541), "LAYER VIEW  /  STRESS MAP OFF", fill=INK, font=_font(17, True))
    printed = [name for name, case in layers["cases"].items() if case["source"] == "gcode"]
    if len(printed) == 2:
        layer_text = "Layer lines derived from both specimen G-code files."
    elif printed:
        layer_text = f"{printed[0].capitalize()} lines from G-code; other guides illustrative."
    else:
        pitch = layers["cases"]["flat"]["nominal_pitch_mm"]
        layer_text = f"Layer lines illustrative ({pitch:g} mm pitch); not toolpaths."
    draw.text((42, 626), layer_text, fill=SUBTLE, font=_font(14))
    draw.text(
        (42, 650),
        f"Deformation shown ×{motion_scale:g}; values unscaled."
        if motion_scale != 1
        else "Deformation shown at true scale.",
        fill=INK,
        font=_font(16, True),
    )
    draw.text(
        (42, 675),
        "Proxy rig · linear elastic simulation · no fracture prediction",
        fill=SUBTLE,
        font=_font(14),
    )

    # Fixed axes. Dots show the exact same fractions as the rendered meshes.
    x0, x1 = 686, 1195
    y0, y1 = 656, 557
    maximum = max(forces.values()) * 1.1
    draw.text((x0, 530), "PREDICTED FORCE VS. MIDSPAN DEFLECTION", fill=INK, font=_font(15, True))
    for pos in (0, 0.5, 1):
        x = round(x0 + (x1 - x0) * pos)
        y = round(y0 + (y1 - y0) * pos)
        draw.line((x, y0, x, y1), fill=BORDER)
        draw.line((x0, y, x1, y), fill=BORDER)
        draw.text((x, 663), f"{reference * pos:.2f}", fill=SUBTLE, font=_font(12), anchor="ma")
        draw.text((x0 - 8, y), f"{maximum * pos:.1f}", fill=SUBTLE, font=_font(12), anchor="rm")
    draw.text((x1, 684), "mm", fill=SUBTLE, font=_font(11), anchor="ra")
    draw.text((x0 - 30, y1), "N", fill=SUBTLE, font=_font(12), anchor="ra")
    for case, color in zip(ORIENTATIONS, (FLAT, UPRIGHT), strict=True):
        end_y = y0 + (y1 - y0) * forces[case] / maximum
        q = fractions[case]
        x, y = x0 + (x1 - x0) * q, y0 + (end_y - y0) * q
        draw.line((x0, y0, x1, end_y), fill=color, width=3)
        draw.ellipse((x - 5, y - 5, x + 5, y + 5), fill=color, outline=BG, width=1)
    return image


def _run(args, timeout, log=None, env=None):
    if log is None:
        subprocess.run(args, check=True, timeout=timeout, env=env)
        return
    with log.open("wb") as stream:
        result = subprocess.run(
            args, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout, check=False, env=env
        )
    if result.returncode:
        raise ValueError(f"{Path(args[0]).name} failed: {log.read_text(errors='replace')[-3500:]}")


def render(
    replay_file,
    destination,
    modes,
    fps,
    motion_scale,
    samples,
    threads,
    label,
    layer_mm=0.2,
    gcode_paths=None,
    show_stress_map=True,
):
    if destination.suffix.lower() != ".mp4" or destination.exists():
        raise ValueError("output must be a new .mp4 file")
    if not math.isfinite(motion_scale) or not 1 <= motion_scale <= 8:
        raise ValueError("motion scale must be between 1 and 8")
    if not 4 <= samples <= 64 or not 1 <= threads <= 16:
        raise ValueError("samples must be 4–64 and threads 1–16")
    if not label.isascii() or not 1 <= len(label) <= 68:
        raise ValueError("label must be 1–68 ASCII characters")
    blender, ffmpeg = (shutil.which(name) for name in ("blender", "ffmpeg"))
    if not blender or not ffmpeg:
        raise ValueError("Blender and FFmpeg must both be on PATH")
    helpers = runpy.run_path(str(Path(__file__).with_name("export_flexure_blender.py")))
    replay = helpers["validate_replay"](json.loads(replay_file.read_text(encoding="utf-8")))
    layer_helpers = runpy.run_path(str(Path(__file__).with_name("flexure_layers.py")))
    layers = layer_helpers["make_profiles"](replay["geometry"], layer_mm, gcode_paths or {})
    ref = replay["reference_deflection_mm"]
    forces = {case: replay["cases"][case]["reference_force_n"] for case in ORIENTATIONS}
    limit = legend_limit(replay["stress_limit_mpa"])
    colors = [helpers[key] for key in ("BLUE", "NEUTRAL", "RED")]
    samples_plan = timeline(modes, fps)
    fractions = [case_fractions(x["mode"], x["factor"], forces) for x in samples_plan]
    distinct = {case: sorted({f[case] for f in fractions}) for case in ORIENTATIONS}
    lookup = {case: {f: i for i, f in enumerate(q, 1)} for case, q in distinct.items()}
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".flexure-film-", dir=destination.parent) as tmp:
        root = Path(tmp)
        plan_file = root / "plan.json"
        plan_file.write_text(
            json.dumps(
                {
                    "fractions": distinct,
                    "stress_limit_mpa": limit,
                    "motion_scale": motion_scale,
                    "samples": samples,
                    "fps": fps,
                    "layers": layers,
                    "show_stress_map": show_stress_map,
                }
            ),
            encoding="utf-8",
        )
        env = dict(os.environ)
        env.setdefault("BLENDER_USER_CONFIG", str(root / "config"))
        print("Rendering both coupon motions in Blender", flush=True)
        _run(
            [
                blender,
                "--background",
                "--threads",
                str(threads),
                "--python-exit-code",
                "1",
                "--python",
                str(Path(__file__).with_name("flexure_comparison_frames.py")),
                "--",
                str(replay_file.resolve()),
                str(plan_file),
                str(root),
            ],
            timeout=480,
            log=root / "blender.log",
            env=env,
        )
        print(f"Compositing {len(samples_plan)} frames", flush=True)
        frames = root / "frames"
        frames.mkdir()
        for i, (sample, q) in enumerate(zip(samples_plan, fractions, strict=True)):
            paths = {
                case: root / case / f"{lookup[case][q[case]]:04d}.png" for case in ORIENTATIONS
            }
            chapter = f"{modes.index(sample['mode']) + 1:02d}/{len(modes):02d}"
            compose_frame(
                sample,
                paths,
                ref,
                forces,
                limit,
                colors,
                motion_scale,
                label,
                chapter,
                layers,
                show_stress_map,
            ).save(frames / f"{i:04d}.png")
        media = root / "film.mp4"
        _run(
            [
                ffmpeg,
                "-nostdin",
                "-v",
                "error",
                "-framerate",
                str(fps),
                "-i",
                str(frames / "%04d.png"),
                "-c:v",
                "libx264",
                "-threads",
                str(threads),
                "-preset",
                "fast",
                "-crf",
                "19",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(media),
            ],
            timeout=150,
        )
        _run(
            [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", str(media), "-f", "null", "-"],
            timeout=90,
        )
        if destination.exists():
            raise ValueError("output already exists")
        media.rename(destination)
    return {
        "frames": len(samples_plan),
        "duration_s": len(samples_plan) / fps,
        "stress_limit_mpa": limit,
        "motion_scale": motion_scale,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--control", choices=("both", *MODES), default="both")
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--motion-scale", type=float, default=1)
    parser.add_argument("--samples", type=int, default=12)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--label", default="Elastic solver replay / generic test coupons")
    parser.add_argument("--layer-mm", type=float, default=0.2)
    parser.add_argument("--flat-gcode", type=Path)
    parser.add_argument("--upright-gcode", type=Path)
    parser.add_argument("--no-stress-map", action="store_true")
    args = parser.parse_args()
    modes = MODES if args.control == "both" else (args.control,)
    try:
        info = render(
            args.replay,
            args.output,
            modes,
            args.fps,
            args.motion_scale,
            args.samples,
            args.threads,
            args.label,
            args.layer_mm,
            {"flat": args.flat_gcode, "upright": args.upright_gcode},
            not args.no_stress_map,
        )
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(info))


if __name__ == "__main__":
    main()
