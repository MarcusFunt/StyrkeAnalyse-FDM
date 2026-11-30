# Flexure workflow

> **Current phase:** the workflow below is implemented, not newly executed in this documentation revision. When the [verification prompt](Codex_Pre_Hardware_Verification_Prompt.md) is assigned, use independent synthetic fixtures and the owner's external published replay archive. See [test-data policy](Pre_Hardware_Test_Data_Policy.md) for permissive, segregated software exercising; neither is actual SOP evidence. Native laboratory files and physical pilot are future work. The reducer expects engineering-valued channels; mapping/unit normalization is not raw sensor calibration. Both displacement channels currently share a unit and sign declaration. See [current state](Current_Project_State.md).

The active SOP path is [three-point bending](Flexure_Protocol.md). The [pilot checklist](Flexure_Pilot.md) is the physical acceptance gate. The Revision D archive and its milestone PDF describe the earlier tensile-first ordering. Current sequencing is in the append-only [development log](04_Development_Log.md).

## Synthetic replay

~~~sh
uv run --locked fdm-strength flexure examples/flexure/golden.csv examples/flexure/golden.json /tmp/flexure-bundles
uv run --locked fdm-strength flexure-replay /tmp/flexure-bundles/PROCESSING_ID
uv run --locked fdm-strength flexure-campaign /tmp/flexure-summary /tmp/flexure-bundles/PROCESSING_ID --depth-step-mm 0.05
~~~

Use the actual directory printed by the first command in place of PROCESSING_ID. The bundle contains the exact CSV and sidecar, derived trace and metrics, and checksum manifest. The synthetic reference gives 120 N, 1,920 N·mm and 72 MPa. The elastic chord gives 29.296875 N/mm, 160,000 N·mm² and 3,000 MPa.

The processing ID depends on raw data SHA-256, reducer version and validated parameters. The bundle manifest records the reducer and analytical source fingerprints. Keep the source revision with CLI output. The formal runner records its exact Git commit and dependency lock with the stage inputs. Use the original reducer revision to replay older bundles. To apply current eligibility rules to old data, create a new bundle from the archived CSV and sidecar. Preserve both processing IDs.

Open **Three-point bending** in the GUI, choose the same native CSV and sidecar, and reopen finished analyses by Run ID. Download the original CSV and the full result trace with its evidence rows. Use the [pilot mapping procedure](Flexure_Pilot.md#map-the-native-export) to prepare a real sidecar. Each acquisition has its own raw-run ID, repeat analyses keep the same physical specimen ID, and the print batch has its own ID.

## External software-test replay

Follow [Pre_Hardware_Test_Data_Policy.md](Pre_Hardware_Test_Data_Policy.md). The five selected Dataverse replay CSVs are primary (supplied ZIP; execution path unconfirmed); the five Baker replay CSVs on the owner's computer are secondary. Use explicit dataset geometry provenance and declared displacement/travel proxy for non-qualifying test previews/calculations; preserve the unknown fields and source records. Exercise all available GUI, import, plotting, reporting and replay paths even if the dataset is not scientifically qualified. Where the current software blocks exploratory results, verify the strict rejection and report the missing permissive test feature; use supported isolated test paths or a segregated harness rather than falsely approving physical data. No archive or derived outputs belong in the actual SOP.

## Campaign reporting

Campaign reports take flexural bundles and reject repeat analyses of one physical specimen. They contain metric-specific counts, spread, trace figures, optional geometry perturbations, and copies of each verified bundle under `evidence/`. Keep external evidence such as calibration observations and photographs alongside the report with the IDs named in the metadata. Geometry perturbation and specimen scatter are independent outputs. Installed uncertainty also depends on the lab's force and displacement evidence.

The report produces orientation contrasts only for declared pairs within the same campaign, acquisition origin, protocol, profile, rate and measurement setup. Span, instrument, fixture, displacement method and displacement reference must match. Record recipe comparability and deviations in the evidence record. For example, save this list as `comparisons.json` with the actual IDs:

```json
[
  {
    "campaign_id": "SYN-BEND",
    "flat_configuration_id": "SYN-DENSE-FLAT",
    "upright_configuration_id": "SYN-DENSE-UP",
    "evidence_id": "record-of-matched-recipes"
  }
]
```

Use `fdm-strength flexure-campaign OUTPUT FLAT_BUNDLE UPRIGHT_BUNDLE --comparisons comparisons.json`. Individual specimen and group outputs remain available for unmatched pairs.

## Optional holdout

Start from the [synthetic holdout plan](../../examples/flexure/holdout.json) and replace dimensions, core, batch IDs and evidence with your pre-test declarations.

~~~sh
uv run --locked fdm-strength flexure-freeze holdout.json frozen.json DENSE_BUNDLE_1 DENSE_BUNDLE_2
uv run --locked fdm-strength flexure-score frozen.json RECORDED_SHA256 errors.json SPARSE_BUNDLE_1
~~~

Keep the printed freeze digest with a timestamped record before observing holdout deflections. The freeze carries the matched dense setup for each sparse coupon. The scorer checks the digest, IDs, geometry, protocol and matched setup, then exports per-specimen errors, orientation summaries and matched-force deflections. Re-freeze older manifests that lack setup evidence before collecting or opening holdout measurements. Predict within the measured chord and comparable conditions.

Dataverse native TXT requires handling the units row and preserving original-to-replay row lineage; no such adapter or external-origin mode is claimed today. Follow [D plan](Dataverse_Integration_Plan.md) and [contract](Dataset_Integration_Contract.md). Until approved implementation, use segregated compatible pure-function/harness tests and record unavailable formal paths.
