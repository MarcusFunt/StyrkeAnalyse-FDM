"""Import the curated Harvard Dataverse PLA flexure archive for software verification.

The adapter intentionally preserves provenance and marks every published result as
ineligible for laboratory validation or material-property claims.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import zipfile
from pathlib import Path, PurePosixPath

from fdm_strength.flexure import canonical_json
from fdm_strength.flexure_bundle import create_bundle

DISTRIBUTION_SHA256 = "f1887cef0e472be018d84122c0461a66f41bf756945190ac588d9eb639b93e18"
UPSTREAM_ARCHIVE_SHA256 = "52ba6bb39eca635c618d0e12c3fed7d64be45ccc6d479ec1ef9fe1e9c7ed7260"
DATASET_DOI = "10.7910/DVN/1ARRM2"
PUBLICATION_DOI = "10.3390/polym14091694"
MAX_ARCHIVE_BYTES = 64 * 1024**2
EXPECTED_SPECIMENS = tuple(f"PLA_0,2_III_{index}" for index in range(1, 6))
EXPECTED_COLUMNS = (
    "time_s",
    "deformation_mm",
    "standard_travel_mm",
    "crosshead_travel_mm",
    "force_N",
)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _member_name(name: str) -> str:
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or "\\" in name:
        raise ValueError(f"unsafe archive member path: {name!r}")
    return name


def _read_member(archive: zipfile.ZipFile, name: str) -> bytes:
    try:
        return archive.read(_member_name(name))
    except KeyError as error:
        raise ValueError(f"archive is missing required member {name!r}") from error


def _verify_checksums(archive: zipfile.ZipFile) -> None:
    names = archive.namelist()
    if len(names) != len(set(names)):
        raise ValueError("archive contains duplicate member names")
    files = {name for name in names if not name.endswith("/")}
    checksums = {}
    for raw_line in _read_member(archive, "SHA256SUMS.txt").decode("utf-8").splitlines():
        if not raw_line.strip():
            continue
        match = re.fullmatch(r"([0-9a-f]{64})  (.+)", raw_line)
        if match is None:
            raise ValueError("SHA256SUMS.txt has an unsupported line")
        digest, name = match.groups()
        _member_name(name)
        if name in checksums:
            raise ValueError(f"duplicate checksum entry for {name!r}")
        checksums[name] = digest
    if set(checksums) != files - {"SHA256SUMS.txt"}:
        raise ValueError("SHA256SUMS.txt does not cover the archive's complete file set")
    for name, expected in checksums.items():
        if _sha256(_read_member(archive, name)) != expected:
            raise ValueError(f"curated archive checksum mismatch for {name!r}")


def _finite_number(row: dict[str, str], column: str, row_number: int) -> float:
    try:
        value = float(row[column])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(f"invalid {column} at data row {row_number}") from error
    if not math.isfinite(value):
        raise ValueError(f"non-finite {column} at data row {row_number}")
    return value


def _inspect_curve(data: bytes, metadata: dict) -> tuple[int, int, float, float]:
    try:
        text = data.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text, newline=""), strict=True)
        if tuple(reader.fieldnames or ()) != EXPECTED_COLUMNS:
            raise ValueError("normalized curve headers differ from the documented five-channel schema")
        times = []
        forces = []
        previous_time = None
        for index, row in enumerate(reader):
            physical_row = index + 2
            time_s = _finite_number(row, "time_s", physical_row)
            force_n = _finite_number(row, "force_N", physical_row)
            displacements = [
                _finite_number(row, name, physical_row)
                for name in ("deformation_mm", "standard_travel_mm", "crosshead_travel_mm")
            ]
            if len(set(displacements)) != 1:
                raise ValueError(
                    "published displacement columns are not identical; force-only import is unsafe"
                )
            if previous_time is not None and time_s <= previous_time:
                raise ValueError(f"timestamps do not increase at physical row {physical_row}")
            times.append(time_s)
            forces.append(force_n)
            previous_time = time_s
    except (csv.Error, UnicodeDecodeError) as error:
        raise ValueError(f"invalid normalized curve CSV: {error}") from error

    if not times:
        raise ValueError("normalized curve has no data rows")
    observed_peak_index = max(range(len(forces)), key=forces.__getitem__)
    observed_peak_force = forces[observed_peak_index]
    expected = metadata["expected_numeric"]
    if len(times) != metadata["rows"] or len(times) != expected["row_count"]:
        raise ValueError("curve row count does not match the published metadata")
    if observed_peak_index != expected["first_peak_index_zero_based"]:
        raise ValueError("first observed peak index does not match the published metadata")
    if not math.isclose(
        observed_peak_force, metadata["peak_force_N"], rel_tol=0.0, abs_tol=1e-9
    ):
        raise ValueError("observed peak force does not match the published metadata")
    if not math.isclose(
        observed_peak_force, expected["peak_force_N"], rel_tol=0.0, abs_tol=1e-9
    ):
        raise ValueError("observed peak force differs from the arithmetic reference")
    max_gap_s = max(right - left for left, right in zip(times, times[1:]))
    if not math.isclose(
        max_gap_s, metadata["max_dt_s"], rel_tol=0.0, abs_tol=1e-8
    ):
        raise ValueError("observed timestamp gap summary differs from the published metadata")
    return len(times), observed_peak_index, observed_peak_force, max_gap_s


def _parameters(
    metadata: dict,
    metadata_bytes: bytes,
    metadata_member: str,
    normalized_bytes: bytes,
    normalized_member: str,
    original_member: str,
    original_bytes: bytes,
    distribution_name: str,
    distribution_sha256: str,
    upstream_archive_sha256: str,
    rows: int,
    peak_index: int,
    peak_force_n: float,
    max_gap_s: float,
) -> dict:
    if metadata.get("dataset_doi") != DATASET_DOI or metadata.get("publication_doi") != PUBLICATION_DOI:
        raise ValueError("sample metadata does not identify the expected dataset and paper")
    if metadata.get("measured_geometry_mm") is not None:
        raise ValueError("this adapter expects unmeasured geometry")
    if metadata.get("actual_acquisition_frequency_Hz") is not None:
        raise ValueError("unexpected source acquisition-frequency claim")
    geometry = metadata["geometry_mm"]
    provenance = {
        "distribution_name": distribution_name,
        "distribution_sha256": distribution_sha256,
        "upstream_archive_sha256": upstream_archive_sha256,
        "dataset_doi": DATASET_DOI,
        "publication_doi": PUBLICATION_DOI,
        "repository_url": metadata["repository_url"],
        "original_member": original_member,
        "original_sha256": _sha256(original_bytes),
        "normalized_member": normalized_member,
        "normalized_sha256": _sha256(normalized_bytes),
        "metadata_member": metadata_member,
        "metadata_sha256": _sha256(metadata_bytes),
        "license_claim": metadata["license"],
        "license_status": "primary_unverified",
        "evidence_class": metadata["evidence_class"],
        "intended_use": "prehardware_software_verification_only",
        "geometry_status": "inferred",
        "orientation_status": "unclassified",
        "displacement_status": "not_independent",
        "failure_event_status": "not_documented",
        "row_count": rows,
        "observed_peak_force_n": peak_force_n,
        "observed_peak_row": peak_index + 2,
        "source_reported_strength_mpa": metadata.get("machine_reported_strength_MPa"),
        "source_metadata": metadata,
    }
    if geometry != {
        "length": 100.0,
        "width": metadata["default_width_mm"],
        "thickness": metadata["default_thickness_mm"],
        "span": 64.0,
    }:
        raise ValueError("inferred geometry differs from the documented curated defaults")
    return {
        "schema_version": 1,
        "test_type": "flexural",
        "source_origin": "published",
        "campaign_id": "DVN-1ARRM2-PLA-III-0.2",
        "raw_run_id": metadata["specimen_id"],
        "specimen_id": metadata["specimen_id"],
        "print_run_id": "DVN-1ARRM2-PLA-group-III",
        "configuration_id": "DVN-1ARRM2-PLA-III-0.2mm-100pct-infill",
        "orientation": "unclassified",
        "profile": "dense",
        "protocol_id": "ISO-178-2019-as-cited",
        "protocol_version": (
            "published export; reported modulus stage 2 mm/min and test stage 10 mm/min"
        ),
        "width_mm": geometry["width"],
        "depth_mm": geometry["thickness"],
        "span_mm": geometry["span"],
        "rate_mm_min": metadata["test_speed_mm_min"],
        "specimen_record_id": metadata_member,
        "csv": {
            "encoding": "utf-8-sig",
            "delimiter": ",",
            "decimal": ".",
            "header_line": 1,
            "time_column": "time_s",
            "time_unit": "s",
            "force_column": "force_N",
            "force_unit": "N",
            "compression": "positive",
            "direct_column": None,
            "crosshead_column": None,
            "displacement_unit": "mm",
            "downward": "positive",
        },
        "machine": {
            "instrument_id": "Zwick/Roell Z250 (source-reported)",
            "fixture_id": "published fixture; physical setup unresolved",
            "displacement_method": "force_only",
            "displacement_reference": (
                "no independent midspan displacement; exported displacement channels are identical"
            ),
            "force_calibration_id": None,
            "force_min_n": None,
            "force_max_n": None,
            "displacement_calibration_id": None,
            "displacement_change_accuracy_mm": None,
            "endpoint_deflection_verified": False,
            "compliance_mm_per_n": None,
            "compliance_calibration_id": None,
            "compliance_residual_mm": None,
            "sample_rate_hz": None,
            "filter_description": "not reported",
            "sampling_evidence_id": None,
        },
        "window": {
            "contact_row": 2,
            "origin_row": 2,
            "loading_start_row": 2,
            "loading_end_row": rows + 1,
            "stop_reason": "acquisition_ended",
            "tare_row": None,
            "toe_offset_mm": 0.0,
            "toe_method": None,
            "max_gap_s": max_gap_s + 1e-9,
            "displacement_tolerance_mm": 0.0,
            "force_drop_n": 1.0,
            "max_chord_residual_fraction": 0.05,
            "max_chord_error_fraction": 0.1,
        },
        "source_provenance": provenance,
        "break_event": None,
        "peak_event": None,
        "exclusion_reason": None,
    }


def import_dataverse_best5(archive_path: Path, output_directory: Path) -> Path:
    """Validate and import the five curated PLA curves into sealed software-only bundles."""
    archive_path = Path(archive_path)
    if archive_path.stat().st_size > MAX_ARCHIVE_BYTES:
        raise ValueError(f"curated archive exceeds {MAX_ARCHIVE_BYTES} bytes")
    archive_bytes = archive_path.read_bytes()
    distribution_sha256 = _sha256(archive_bytes)
    if distribution_sha256 != DISTRIBUTION_SHA256:
        raise ValueError(
            "archive SHA-256 does not match the reviewed Best5 package; "
            f"observed {distribution_sha256}"
        )

    try:
        archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
    except zipfile.BadZipFile as error:
        raise ValueError(f"invalid curated ZIP archive: {error}") from error

    with archive:
        if archive.testzip() is not None:
            raise ValueError("curated ZIP has a CRC failure")
        for name in archive.namelist():
            _member_name(name)
        _verify_checksums(archive)

        source = json.loads(_read_member(archive, "Provenance/source.json"))
        if source.get("source_dataset_doi") != DATASET_DOI:
            raise ValueError("curated archive identifies an unexpected dataset")
        if source.get("paper_doi") != PUBLICATION_DOI:
            raise ValueError("curated archive identifies an unexpected paper")
        upstream_sha256 = source.get("source_archive_sha256")
        if upstream_sha256 != UPSTREAM_ARCHIVE_SHA256:
            raise ValueError("curated archive's upstream source hash differs from the reviewed record")
        if source.get("license") != (
            "CC0 1.0 reported by secondary Fraunhofer catalogue; primary not independently verified"
        ):
            raise ValueError("curated archive license caveat differs from the reviewed record")

        manifest = json.loads(_read_member(archive, "manifest.json"))
        specimen_ids = [record["specimen_id"] for record in manifest]
        if tuple(specimen_ids) != EXPECTED_SPECIMENS:
            raise ValueError("curated manifest specimen set or order differs from reviewed Best5")

        output_directory = Path(output_directory)
        bundles_directory = output_directory / "bundles"
        imported = []
        for record in manifest:
            specimen_id = record["specimen_id"]
            sample_folder = specimen_id.replace(",", "p")
            normalized_member = f"Samples/{sample_folder}/source_channels.csv"
            metadata_member = f"Samples/{sample_folder}/metadata.json"
            original_filename = record["source_filename"]
            if Path(original_filename).name != original_filename or "\\" in original_filename:
                raise ValueError(f"unsafe original source filename {original_filename!r}")
            original_member = f"Original/{original_filename}"
            normalized_bytes = _read_member(archive, normalized_member)
            metadata_bytes = _read_member(archive, metadata_member)
            original_bytes = _read_member(archive, original_member)
            metadata = json.loads(metadata_bytes)

            if _sha256(normalized_bytes) != record["sha256_source_channels"]:
                raise ValueError(f"normalized curve hash mismatch for {specimen_id}")
            if _sha256(original_bytes) != record["sha256_original"]:
                raise ValueError(f"original TXT hash mismatch for {specimen_id}")
            if record["sha256_original"] != metadata["sha256_original"]:
                raise ValueError(f"manifest and sample original hashes differ for {specimen_id}")
            if metadata["source_filename"] != original_filename:
                raise ValueError(f"source filename differs between records for {specimen_id}")
            rows, peak_index, peak_force_n, max_gap_s = _inspect_curve(normalized_bytes, metadata)
            parameters = _parameters(
                metadata,
                metadata_bytes,
                metadata_member,
                normalized_bytes,
                normalized_member,
                original_member,
                original_bytes,
                archive_path.name,
                distribution_sha256,
                upstream_sha256,
                rows,
                peak_index,
                peak_force_n,
                max_gap_s,
            )
            bundle = create_bundle(
                normalized_bytes, canonical_json(parameters), bundles_directory
            )
            result = json.loads((bundle / "result.json").read_bytes())
            imported.append(
                {
                    "specimen_id": specimen_id,
                    "processing_id": result["processing_id"],
                    "bundle": f"bundles/{result['processing_id']}",
                    "source_original_sha256": _sha256(original_bytes),
                    "source_normalized_sha256": _sha256(normalized_bytes),
                    "observed_peak_force_n": result["metrics"]["peak_force_n"]["value"],
                    "observed_peak_row": result["endpoints"]["observed_peak_row"],
                    "all_metrics_ineligible_reason": "published_software_verification_only",
                }
            )

    index = {
        "schema_version": 1,
        "dataset_doi": DATASET_DOI,
        "publication_doi": PUBLICATION_DOI,
        "distribution_name": archive_path.name,
        "distribution_sha256": distribution_sha256,
        "upstream_archive_sha256": UPSTREAM_ARCHIVE_SHA256,
        "intended_use": "prehardware_software_verification_only",
        "bundles": imported,
    }
    output_directory.mkdir(parents=True, exist_ok=True)
    index_path = output_directory / "published-import-index.json"
    index_path.write_bytes(canonical_json(index))
    return index_path
