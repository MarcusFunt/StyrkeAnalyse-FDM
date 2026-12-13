"""Specimen-level flexure reporting from verified, replayable evidence bundles."""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from collections.abc import Iterable
from html import escape
from pathlib import Path
from shutil import copyfile
from statistics import mean, stdev
from tempfile import TemporaryDirectory

from pydantic import TypeAdapter

from fdm_strength.flexure import (
    PEAK_DEPENDENT_METRICS,
    Record,
    Text,
    canonical_json,
    measurement_setup,
    peak_capture_assessment,
    reduce_flexure,
)
from fdm_strength.flexure_bundle import FILES, replay_bundle

METADATA_STRATUM = (
    "campaign_id",
    "source_origin",
    "protocol_id",
    "protocol_version",
    "profile",
    "rate_mm_min",
)
STRATUM = (
    *METADATA_STRATUM,
    "displacement_method",
    "displacement_reference",
    "span_mm",
    "instrument_id",
    "fixture_id",
)
GROUP = (*STRATUM, "orientation", "configuration_id")


class OrientationComparison(Record):
    campaign_id: Text
    flat_configuration_id: Text
    upright_configuration_id: Text
    evidence_id: Text


def measurement_sensitivity(
    source: bytes, parameters: dict, result: dict, dimension_steps_mm: dict[str, float]
) -> dict:
    """Perturb measured dimensions one at a time; recompute thresholds from raw data."""
    output = {}
    for dimension, step in dimension_steps_mm.items():
        if (
            dimension not in ("width_mm", "depth_mm", "span_mm")
            or not 0 < step < parameters[dimension]
        ):
            raise ValueError(f"invalid measurement perturbation for {dimension}")
        base = parameters[dimension]
        variants = [
            reduce_flexure(source, {**parameters, dimension: base + sign * step})
            for sign in (-1, 1)
        ]
        output[dimension] = {
            "perturbation_mm": step,
            "metrics": {
                key: {
                    "baseline": metric["value"],
                    "minus": variants[0]["metrics"][key]["value"],
                    "plus": variants[1]["metrics"][key]["value"],
                }
                for key, metric in result["metrics"].items()
            },
        }
    return output


def _summary(rows: list[dict]) -> dict:
    values = [row["value"] for row in rows if row["eligible"]]
    accepted_batches = {row["print_run_id"] for row in rows if row["eligible"]}
    return {
        "n_specimens": len(rows),
        "n_valid": len(values),
        "n_print_runs": len({row["print_run_id"] for row in rows}),
        "n_valid_print_runs": len(accepted_batches),
        "mean": mean(values) if values else None,
        "sample_sd": stdev(values) if len(values) > 1 else None,
    }


def campaign_report(
    bundles: list[Path],
    dimension_steps_mm: dict[str, float] | None = None,
    comparisons: list[dict] | None = None,
):
    """Return one row per specimen/metric, aggregate tables, and the verified traces."""
    if not bundles:
        raise ValueError("provide at least one flexure bundle")
    traces = []
    uncertainty = {}

    def replayed():
        for directory in bundles:
            result = replay_bundle(directory)
            if dimension_steps_mm:
                uncertainty[result["processing_id"]] = measurement_sensitivity(
                    (directory / "source.csv").read_bytes(),
                    result["metadata"],
                    result,
                    dimension_steps_mm,
                )
            yield result

    def record_trace(identity: dict, result: dict) -> None:
        traces.append((identity, result))

    report = summarize_flexure(replayed(), comparisons, on_result=record_trace)
    report["geometry_sensitivity"] = uncertainty
    return report, traces


def summarize_flexure(
    results: Iterable[dict], comparisons: list[dict] | None = None, *, on_result=None
) -> dict:
    """Use the same eligibility, setup matching and grouping for bundles and sealed Runs."""
    declared = {}
    supplied = [] if comparisons is None else comparisons
    for comparison in TypeAdapter(list[OrientationComparison]).validate_python(supplied):
        key = (
            comparison.campaign_id,
            comparison.flat_configuration_id,
            comparison.upright_configuration_id,
        )
        if key in declared:
            raise ValueError(f"duplicate orientation comparison {key}")
        declared[key] = comparison.evidence_id
    identifiers: dict[str, set] = {
        field: set() for field in ("specimen_id", "raw_run_id", "raw_sha256", "processing_id")
    }
    rows = []
    grouped = defaultdict(list)
    evidence = {}
    for result in results:
        metadata = result["metadata"]
        keyspace = (metadata["campaign_id"], metadata["source_origin"])
        for field, seen in identifiers.items():
            value = (*keyspace, metadata[field]) if field in metadata else result[field]
            if value in seen:
                raise ValueError(f"duplicate {field}; select one primary run per specimen")
            seen.add(value)
        identity = {
            key: metadata[key]
            for key in (
                *METADATA_STRATUM,
                "orientation",
                "configuration_id",
                "specimen_id",
                "print_run_id",
                "raw_run_id",
            )
        }
        identity.update(measurement_setup(metadata))
        identity.update(
            processing_id=result["processing_id"],
            raw_sha256=result["raw_sha256"],
            bundle=f"evidence/{result['processing_id']}",
            exclusion_reason=result["exclusion_reason"],
            reducer_version=result["reducer_version"],
        )
        evidence[result["processing_id"]] = {
            "bundle": identity["bundle"],
            "raw_sha256": result["raw_sha256"],
            "reducer_version": result["reducer_version"],
            "metadata": metadata,
            "quality_flags": result["quality_flags"],
        }
        if on_result is not None:
            on_result(identity, result)
        peak_status = peak_capture_assessment(metadata)
        machine = metadata.get("machine") or {}
        for metric, entry in result["metrics"].items():
            reason = entry["reason"]
            if metric in PEAK_DEPENDENT_METRICS and peak_status == "unverified":
                reason = reason or "peak_capture_unverified"
            row = {
                **identity,
                "peak_capture_status": peak_status,
                "peak_validation_reference": machine.get("sampling_evidence_id"),
                "peak_validation_sha256": machine.get("peak_validation_sha256"),
                "peak_validation_reviewer": machine.get("peak_validation_reviewer"),
                "peak_validation_scope": machine.get("peak_validation_scope"),
                "metric": metric,
                "value": entry["value"],
                "unit": entry["unit"],
                "reason": reason,
                "source_rows": entry["rows"],
                "eligible": entry["value"] is not None and reason is None,
            }
            grouped[tuple(identity[key] for key in GROUP) + (metric, entry["unit"])].append(row)
            rows.append(row)
    groups = [
        {**dict(zip((*GROUP, "metric", "unit"), key)), **_summary(members)}
        for key, members in grouped.items()
    ]
    strata = defaultdict(list)
    for group in groups:
        strata[tuple(group[key] for key in STRATUM) + (group["metric"], group["unit"])].append(
            group
        )
    contrasts = []
    matched = set()
    for key, comparable in strata.items():
        available = {
            (group["orientation"], group["configuration_id"]): group for group in comparable
        }
        for pair, evidence_id in declared.items():
            campaign_id, flat_id, upright_id = pair
            flat = available.get(("flat", flat_id))
            upright = available.get(("upright", upright_id))
            if campaign_id != key[0] or flat is None or upright is None:
                continue
            matched.add(pair)
            if flat["n_valid"] and upright["n_valid"]:
                contrasts.append(
                    {
                        **dict(zip((*STRATUM, "metric", "unit"), key)),
                        "flat_configuration": flat_id,
                        "upright_configuration": upright_id,
                        "comparison_evidence_id": evidence_id,
                        "upright_minus_flat": upright["mean"] - flat["mean"],
                    }
                )
    return {
        "schema_version": 2,
        "specimen_metrics": rows,
        "groups": groups,
        "contrasts": contrasts,
        "unmatched_comparisons": [
            {
                "campaign_id": pair[0],
                "flat_configuration_id": pair[1],
                "upright_configuration_id": pair[2],
                "evidence_id": declared[pair],
                "reason": "missing_pair_or_different_measurement_setup",
            }
            for pair in sorted(declared.keys() - matched)
        ],
        "specimen_evidence": evidence,
    }


def _write_csv(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _trace_segments(trace: list[dict], x_key: str, max_gap_s: float) -> list[list[dict]]:
    segments = []
    current = []
    previous_time = None
    for point in trace:
        x, force, time = point[x_key], point["force_n"], point["time_s"]
        if x is None or force is None or time is None:
            if current:
                segments.append(current)
                current = []
            previous_time = None
            continue
        if previous_time is not None and (
            time <= previous_time or time - previous_time > max_gap_s
        ):
            if current:
                segments.append(current)
                current = []
        current.append(point)
        previous_time = time
    if current:
        segments.append(current)
    return segments


def _sample_trace_segment(segment: list[dict], evidence: set[int], budget: int) -> list[dict]:
    if len(segment) <= budget:
        return segment
    stride = max(1, (len(segment) + max(1, budget // 4) - 1) // max(1, budget // 4))
    selected = {0, len(segment) - 1}
    for start in range(0, len(segment), stride):
        end = min(len(segment), start + stride)
        bucket = range(start, end)
        selected.add(min(bucket, key=lambda index: segment[index]["force_n"]))
        selected.add(max(bucket, key=lambda index: segment[index]["force_n"]))
        selected.update(index for index in bucket if segment[index]["row"] in evidence)
    return [segment[index] for index in sorted(selected)]


def _draw_trace(path: Path, identity: dict, result: dict) -> None:
    trace = result["trace"]
    uses_deflection = any(point["deflection_mm"] is not None for point in trace)
    x_key = "deflection_mm" if uses_deflection else "time_s"
    window = result.get("metadata", {}).get("window", {})
    max_gap_s = window.get("max_gap_s")
    continuity_available = (
        isinstance(max_gap_s, (int, float))
        and not isinstance(max_gap_s, bool)
        and math.isfinite(max_gap_s)
        and max_gap_s > 0
    )
    if continuity_available:
        trace_parts = _trace_segments(trace, x_key, max_gap_s)
    else:
        trace_parts = [
            [point for point in trace if point[x_key] is not None and point["force_n"] is not None]
        ]
    observed = [(point[x_key], point["force_n"]) for part in trace_parts for point in part]
    if not observed:
        return
    xmin = min(x for x, _ in observed)
    ymin = min(y for _, y in observed)
    xmax = max(x for x, _ in observed)
    ymax = max(y for _, y in observed)
    evidence = {row for item in result["metrics"].values() for row in item["rows"]}
    total = sum(len(part) for part in trace_parts)
    sampled_parts = []
    remaining_budget = 6000
    remaining_points = total
    for index, part in enumerate(trace_parts):
        if index == len(trace_parts) - 1:
            budget = min(len(part), max(1, remaining_budget))
        else:
            budget = min(
                len(part),
                max(1, int(remaining_budget * len(part) / max(1, remaining_points))),
            )
        sampled_parts.append(_sample_trace_segment(part, evidence, budget))
        remaining_budget -= budget
        remaining_points -= len(part)
    commands = []
    for part in sampled_parts:
        for index, point in enumerate(part):
            x, y = point[x_key], point["force_n"]
            px = 77 + 620 * (x - xmin) / (xmax - xmin or 1)
            py = 352 - 300 * (y - ymin) / (ymax - ymin or 1)
            commands.append(f"{'L' if index else 'M'}{px:.2f},{py:.2f}")
    if continuity_available:
        trace_markup = (
            f'<path d="{" ".join(commands)}" fill="none" stroke="#116b65" stroke-width="1.6"/>'
        )
    else:
        markers = []
        for point in (point for part in sampled_parts for point in part):
            x, y = point[x_key], point["force_n"]
            px = 77 + 620 * (x - xmin) / (xmax - xmin or 1)
            py = 352 - 300 * (y - ymin) / (ymax - ymin or 1)
            markers.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="1.6"/>')
        trace_markup = (
            '<g fill="#116b65">' + "".join(markers) + '</g><text x="78" y="46" font-size="10">'
            "Ingen registreret grænse for måleinterval; punkter vises uden forbindelseslinje"
            "</text>"
        )
    # Annotate the observed maximum only when the reducer provides peak evidence.
    # This is not a statement that fracture or dynamic peak fidelity is verified.
    peak_rows = result["metrics"].get("peak_force_n", {}).get("rows", [])
    peak_candidates = [point for part in trace_parts for point in part
                       if point["row"] in peak_rows]
    if peak_candidates:
        peak_point = max(peak_candidates, key=lambda point: point["force_n"])
        px = 77 + 620 * (peak_point[x_key] - xmin) / (xmax - xmin or 1)
        py = 352 - 300 * (peak_point["force_n"] - ymin) / (ymax - ymin or 1)
        label_x = min(685, max(155, px - 8))
        label_y = max(45, py - 9)
        peak_text = f"{peak_point['force_n']:.3g}".replace(".", ",")
        trace_markup += (
            f'<circle cx="{px:.2f}" cy="{py:.2f}" r="3" fill="white" stroke="#116b65"/>'
            f'<text x="{label_x:.2f}" y="{label_y:.2f}" text-anchor="end" '
            f'font-family="sans-serif" font-size="11" fill="#52616b" '
            f'stroke="white" stroke-width="2.5" paint-order="stroke">F<tspan '
            f'baseline-shift="sub" font-size="8">maks</tspan> = {peak_text} N'
            '<title>Observeret maksimum; ikke nødvendigvis verificeret brudkraft</title></text>'
        )
    x_label = "Midterudbøjning (mm)" if uses_deflection else "Tid (s)"
    label = escape(
        f"{identity['specimen_id']} · " + {"flat": "Flad", "upright": "Stående"}.get(identity["orientation"], identity["orientation"])
    )
    origin_label = {"synthetic": "Syntetiske data", "published": "Publicerede data", "laboratory": "Laboratoriedata"}.get(identity["source_origin"], identity["source_origin"])
    grid_markup = ""
    for i in range(1, 5):
        xp, yp = 77 + 620*i/5, 352 - 300*i/5
        xv, yv = xmin + (xmax-xmin)*i/5, ymin + (ymax-ymin)*i/5
        grid_markup += (
            f'<line x1="{xp}" y1="52" x2="{xp}" y2="352" stroke="#e8edf0"/>'
            f'<line x1="77" y1="{yp}" x2="697" y2="{yp}" stroke="#e8edf0"/>'
            f'<text x="{xp}" y="373" text-anchor="middle" font-size="11">{xv:.3g}</text>'
            f'<text x="69" y="{yp+4}" text-anchor="end" font-size="11">{yv:.3g}</text>'
        )
    grid_markup = '<g font-family="sans-serif" fill="#52616b">' + grid_markup + '</g>'
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 440" role="img">'
        f'<title>Force trace for {label}</title><rect width="740" height="440" fill="white"/>'
        '<g font-family="sans-serif" fill="#172534">'
        f'<text x="20" y="28" font-size="17">{label}</text>'
        '<text x="24" y="202" transform="rotate(-90 24 202)">Kraft (N)</text>'
        f'<text x="330" y="399">{x_label}</text>'
        f'<text x="42" y="357">{ymin:.3g}</text><text x="42" y="56">{ymax:.3g}</text>'
        f'<text x="77" y="373">{xmin:.3g}</text><text x="670" y="373">{xmax:.3g}</text>'
        '</g>' + grid_markup + '<path d="M77 52 V352 H697" fill="none" stroke="#172534"/>'
        f"{trace_markup}"
        f'<text x="370" y="431" text-anchor="middle" font-family="sans-serif" font-size="10" fill="#64748b">{escape(origin_label)}</text>'
        "</svg>\n",
        encoding="utf-8",
    )



def _overlay_key(identity: dict, result: dict) -> tuple:
    # Span variation is retained, not silently normalized. This is a descriptive
    # force overlay, not an eligibility claim for a matched strength comparison.
    coordinate = "deflection_mm" if any(p["deflection_mm"] is not None
                                         for p in result["trace"]) else "time_s"
    return (*[identity.get(k) for k in STRATUM if k != "span_mm"], coordinate)


def _draw_overlay(path: Path, entries: list[tuple[dict, dict]]) -> bool:
    """Shared-axis descriptive curves; preserve gaps and observed peak evidence."""
    if len(entries) < 2:
        return False
    key = _overlay_key(*entries[0])
    if any(_overlay_key(*entry) != key for entry in entries):
        raise ValueError("overlay requires one origin, measurement setup and coordinate")
    x_key = key[-1]
    traces = []
    for identity, result in entries:
        trace = result["trace"]
        gap = result.get("metadata", {}).get("window", {}).get("max_gap_s")
        continuous = isinstance(gap, (int, float)) and not isinstance(gap, bool) and math.isfinite(gap) and gap > 0
        parts = (_trace_segments(trace, x_key, gap) if continuous else
                 [[p for p in trace if p[x_key] is not None and p["force_n"] is not None]])
        parts = [part for part in parts if part]
        if parts:
            traces.append((identity, result, continuous, parts))
    if len(traces) < 2:
        return False
    obs = [p for _, _, _, parts in traces for part in parts for p in part]
    xmin, xmax = min(0., min(p[x_key] for p in obs)), max(p[x_key] for p in obs)
    ymin, ymax = min(0., min(p["force_n"] for p in obs)), max(p["force_n"] for p in obs)
    if xmax == xmin: xmax += 1.
    if ymax == ymin: ymax += 1.
    def nice_step(value):
        power = 10 ** math.floor(math.log10(value / 5))
        return next(v * power for v in (1, 2, 2.5, 5, 10) if v * power >= value / 5)
    xstep, ystep = nice_step(xmax-xmin), nice_step(ymax-ymin)
    xmin, xmax = math.floor(xmin/xstep)*xstep, math.ceil(xmax/xstep)*xstep
    ymin, ymax = math.floor(ymin/ystep)*ystep, math.ceil(ymax/ystep)*ystep
    xspan, yspan = xmax-xmin, ymax-ymin
    X=lambda x: 82+710*(x-xmin)/xspan
    Y=lambda y: 440-345*(y-ymin)/yspan
    fmt=lambda n: f"{n:.3g}".replace(".", ",")
    colors={"flat":"#176b87","upright":"#b65c39"}
    names={"flat":"Flad","upright":"Stående"}
    pieces=['<svg xmlns="http://www.w3.org/2000/svg" width="870" height="530" viewBox="0 0 870 530" role="img">',
            '<title>Sammenligning af kraftkurver</title><rect width="870" height="530" fill="white"/>',
            '<g font-family="sans-serif" fill="#172534">',
            '<desc>Fælles akser; beskrivende sammenligning. Fmaks er største observerede prøveværdi pr. gruppe, ikke nødvendigvis verificeret brudkraft.</desc>',
            '<text x="25" y="268" transform="rotate(-90 25 268)" font-size="14">Kraft (N)</text>',
            f'<text x="437" y="487" text-anchor="middle" font-size="14">{"Midterudbøjning (mm)" if x_key=="deflection_mm" else "Tid (s)"}</text>']
    for i in range(round(xspan/xstep)+1):
        value=xmin+i*xstep; x=X(value)
        pieces.extend([f'<line x1="{x:.2f}" x2="{x:.2f}" y1="95" y2="440" stroke="#e8edf0"/>',
                       f'<text x="{x:.2f}" y="458" text-anchor="middle" font-size="11">{fmt(value)}</text>'])
    for i in range(round(yspan/ystep)+1):
        value=ymin+i*ystep; y=Y(value)
        pieces.extend([f'<line x1="82" x2="792" y1="{y:.2f}" y2="{y:.2f}" stroke="#e8edf0"/>',
                       f'<text x="73" y="{y+4:.2f}" text-anchor="end" font-size="11">{fmt(value)}</text>'])
    pieces.append('<path d="M82 95 V440 H792" fill="none" stroke="#172534"/>')
    peaks = {}
    counts = defaultdict(int)
    for identity, result, continuous, parts in traces:
        orientation = identity.get("orientation", "unknown")
        color = colors.get(orientation, "#687580")
        counts[orientation]+=1
        evidence = {r for m in result["metrics"].values() for r in m["rows"]}
        peak_rows = result["metrics"].get("peak_force_n", {}).get("rows", [])
        candidates = [p for part in parts for p in part if p["row"] in peak_rows]
        if candidates:
            point = max(candidates, key=lambda p:p["force_n"])
            if orientation not in peaks or point["force_n"]>peaks[orientation]["force_n"]:
                peaks[orientation]=point
        pieces.append(f'<g opacity="0.76"><title>{escape(str(identity.get("specimen_id")))}</title>')
        for part in parts:
            sampled = _sample_trace_segment(part,evidence,max(2,2400//len(parts)))
            if continuous:
                d=" ".join(f"{'L' if i else 'M'}{X(p[x_key]):.2f},{Y(p['force_n']):.2f}" for i,p in enumerate(sampled))
                pieces.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="1.5"/>')
                if len(sampled)==1:
                    pieces.append(f'<circle cx="{X(sampled[0][x_key]):.2f}" cy="{Y(sampled[0]["force_n"]):.2f}" r="1.5" fill="{color}"/>')
            else:
                pieces.extend(f'<circle cx="{X(p[x_key]):.2f}" cy="{Y(p["force_n"]):.2f}" r="1.2" fill="{color}"/>' for p in sampled)
        pieces.append('</g>')
    for i,orientation in enumerate(sorted(counts)):
        color=colors.get(orientation,"#687580")
        x=82+220*i
        pieces.append(f'<line x1="{x}" x2="{x+25}" y1="73" y2="73" stroke="{color}" stroke-width="2.5"/>')
        pieces.append(f'<text x="{x+32}" y="77" font-size="12">{escape(names.get(orientation,str(orientation)))} (n={counts[orientation]})</text>')
        if orientation in peaks:
            p=peaks[orientation]; px,py=X(p[x_key]),Y(p["force_n"])
            pieces.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="3" fill="white" stroke="{color}"/>')
            pieces.append(f'<text x="{max(160,min(780,px-7)):.2f}" y="{max(89,py-7):.2f}" text-anchor="end" font-size="11" fill="{color}" stroke="white" stroke-width="3" paint-order="stroke">F<tspan baseline-shift="sub" font-size="8">maks</tspan> = {fmt(p["force_n"])} N</text>')
    origin = entries[0][0].get("source_origin", "")
    footer = {"synthetic": "Syntetiske data", "published": "Publicerede data", "laboratory": "Laboratoriedata"}.get(origin, origin)
    pieces.append(f'<text x="435" y="519" text-anchor="middle" font-size="11" fill="#64748b">{escape(footer)}</text></g></svg>')
    path.write_text("".join(pieces),encoding="utf-8")
    return True



def write_campaign(
    bundles: list[Path],
    output: Path,
    steps: dict[str, float] | None = None,
    comparisons: list[dict] | None = None,
) -> None:
    if output.exists():
        raise FileExistsError(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        staging = Path(temporary) / "campaign"
        evidence = staging / "evidence"
        evidence.mkdir(parents=True)
        copies = [evidence / str(index) for index in range(len(bundles))]
        for bundle, copy in zip(bundles, copies, strict=True):
            copy.mkdir()
            for name in (*FILES, "manifest.json"):
                copyfile(bundle / name, copy / name)
        report, traces = campaign_report(copies, steps, comparisons)
        figures = {}
        for copy, (identity, result) in zip(copies, traces, strict=True):
            copy.rename(staging / identity["bundle"])
            processing_id = identity["processing_id"]
            filename = f"{processing_id}.svg"
            _draw_trace(staging / filename, identity, result)
            figures[processing_id] = filename if (staging / filename).is_file() else None
        overlay_groups = defaultdict(list)
        for identity, result in traces:
            overlay_groups[_overlay_key(identity, result)].append((identity, result))
        report["trace_overlays"] = []
        for i, entries in enumerate(overlay_groups.values(), 1):
            relative = f"overlays/overlay-{i:02d}.svg"
            (staging / "overlays").mkdir(exist_ok=True)
            if _draw_overlay(staging / relative, entries):
                report["trace_overlays"].append({
                    "file": relative,
                    "processing_ids": [identity["processing_id"] for identity, _ in entries],
                    "interpretation": "descriptive_only",
                })
        for row in report["specimen_metrics"]:
            row["trace_figure"] = figures[row["processing_id"]]
        (staging / "campaign.json").write_bytes(canonical_json(report))
        _write_csv(staging / "specimen-metrics.csv", report["specimen_metrics"])
        _write_csv(staging / "group-metrics.csv", report["groups"])
        if report["contrasts"]:
            _write_csv(staging / "orientation-contrasts.csv", report["contrasts"])
        staging.rename(output)
