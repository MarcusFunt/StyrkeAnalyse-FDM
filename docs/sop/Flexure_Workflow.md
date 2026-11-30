# Flexure workflow

The active SOP path is [three-point bending](Flexure_Protocol.md). The [pilot checklist](Flexure_Pilot.md) is the physical acceptance gate. The Revision D archive and its milestone PDF describe the earlier tensile-first ordering. Current sequencing is in the append-only [development log](04_Development_Log.md).

## Synthetic replay

~~~sh
uv run --locked fdm-strength flexure examples/flexure/golden.csv examples/flexure/golden.json /tmp/flexure-bundles
uv run --locked fdm-strength flexure-replay /tmp/flexure-bundles/PROCESSING_ID
uv run --locked fdm-strength flexure-campaign /tmp/flexure-summary /tmp/flexure-bundles/PROCESSING_ID --depth-step-mm 0.05
~~~

Use the actual directory printed by the first command in place of PROCESSING_ID. The bundle contains the exact CSV and sidecar, derived trace and metrics, and checksum manifest. The synthetic reference gives 120 N, 1,920 N·mm and 72 MPa. The elastic chord gives 29.296875 N/mm, 160,000 N·mm² and 3,000 MPa.

The processing ID depends on raw data SHA-256, reducer version and validated parameters. Archive the source revision with CLI output. The formal runner records its exact Git commit and dependency lock together with its immutable stage inputs. For an own experiment replace the demo settings and fill out the specimen and machine evidence referenced by the sidecar. Use a distinct raw-run ID for each acquisition, keep a stable physical specimen ID for repeated analysis, and record the print batch separately.

Open **Three-point bending** in the GUI, choose the same native CSV and sidecar, and reopen finished analyses by Run ID. Download the original CSV and the full result trace with its evidence rows. CLI, runner and browser derive the metrics through the same reducer. Legacy tensile workspaces keep their save and import workflow. Campaign reports take flexural bundles and reject repeat analyses masquerading as physical replicates. Protocol version, profile, displacement method and recipe distinguish groups. Output includes metric-specific counts, spread, specimen and batch identifiers, trace figures, and optional raw-trace geometry perturbations.

## Optional holdout

Start from the [synthetic holdout plan](../../examples/flexure/holdout.json) and replace dimensions, core, batch IDs and evidence with your pre-test declarations.

~~~sh
uv run --locked fdm-strength flexure-freeze holdout.json frozen.json DENSE_BUNDLE_1 DENSE_BUNDLE_2
uv run --locked fdm-strength flexure-score frozen.json RECORDED_SHA256 errors.json SPARSE_BUNDLE_1
~~~

Keep the printed freeze digest with a timestamped record before observing holdout deflections. The scorer checks the recorded digest, IDs, geometry and protocol, then exports per-specimen errors, orientation summaries and matched-force deflections. Use the measured group calibration values and the simple elastic model only within the measured chord and comparable conditions.
