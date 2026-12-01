"""Specimen-level flexure reporting from verified, replayable evidence bundles."""

from __future__ import annotations

import csv
from collections import defaultdict
from collections.abc import Iterable
from html import escape
from pathlib import Path
from shutil import copyfile
from statistics import mean, stdev
from tempfile import TemporaryDirectory

from pydantic import TypeAdapter

from fdm_strength.flexure import Record, Text, canonical_json, measurement_setup, reduce_flexure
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
        for metric, entry in result["metrics"].items():
            row = {
                **identity,
                "metric": metric,
                "value": entry["value"],
                "unit": entry["unit"],
                "reason": entry["reason"],
                "source_rows": entry["rows"],
                "eligible": entry["value"] is not None and entry["reason"] is None,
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


def _draw_trace(path: Path, identity: dict, result: dict) -> None:
    trace = result["trace"]
    uses_deflection = any(point["deflection_mm"] is not None for point in trace)
    x_key = "deflection_mm" if uses_deflection else "time_s"
    observed = [
        (point[x_key], point["force_n"])
        for point in trace
        if point[x_key] is not None and point["force_n"] is not None
    ]
    if not observed:
        return
    xmin = min(x for x, _ in observed)
    ymin = min(y for _, y in observed)
    xmax = max(x for x, _ in observed)
    ymax = max(y for _, y in observed)
    evidence = {row for item in result["metrics"].values() for row in item["rows"]}
    stride = max(1, len(trace) // 6000)
    previous = None
    segments = []
    for idx, point in enumerate(trace):
        x, y = point[x_key], point["force_n"]
        if x is None or y is None:
            previous = None
            continue
        if idx % stride and point["row"] not in evidence and idx < len(trace) - 1:
            continue
        px = 77 + 620 * (x - xmin) / (xmax - xmin or 1)
        py = 352 - 300 * (y - ymin) / (ymax - ymin or 1)
        segments.append(f"{'L' if previous else 'M'}{px:.2f},{py:.2f}")
        previous = point
    x_label = "Midspan deflection (mm)" if uses_deflection else "Time (s)"
    label = escape(
        f"{identity['specimen_id']} · {identity['orientation']} · {identity['source_origin']}"
    )
    path.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 740 418" role="img">'
        f'<title>Force trace for {label}</title><rect width="740" height="418" fill="white"/>'
        '<g font-family="sans-serif" fill="#172534">'
        f'<text x="20" y="28" font-size="17">{label}</text>'
        '<text x="24" y="202" transform="rotate(-90 24 202)">Force (N)</text>'
        f'<text x="330" y="399">{x_label}</text>'
        f'<text x="42" y="357">{ymin:.3g}</text><text x="42" y="56">{ymax:.3g}</text>'
        f'<text x="77" y="373">{xmin:.3g}</text><text x="670" y="373">{xmax:.3g}</text>'
        '</g><path d="M77 52 V352 H697" fill="none" stroke="#172534"/>'
        f'<path d="{" ".join(segments)}" fill="none" stroke="#116b65" stroke-width="1.6"/>'
        "</svg>\n",
        encoding="utf-8",
    )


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
        for row in report["specimen_metrics"]:
            row["trace_figure"] = figures[row["processing_id"]]
        (staging / "campaign.json").write_bytes(canonical_json(report))
        _write_csv(staging / "specimen-metrics.csv", report["specimen_metrics"])
        _write_csv(staging / "group-metrics.csv", report["groups"])
        if report["contrasts"]:
            _write_csv(staging / "orientation-contrasts.csv", report["contrasts"])
        staging.rename(output)
