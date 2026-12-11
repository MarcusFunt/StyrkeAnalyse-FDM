# Synthetic 3PB acquisition scenario generator V2.1

This standalone generator creates protocol-2-shaped synthetic three-point-bending acquisition records for StyrkeAnalyse-FDM. Every generated reading is simulated; the fictional device identifier and outputs are not physical captures, calibration evidence, or SOP experiment results.

## Included source

- `generate_protocol2_scenarios.py` — deterministic scenario definitions and acquisition-record generation.
- `source_model_bundle.zip` — the OpenModelica model, generation source and log, and the three synthetic force/support-reaction truth curves required by the generator. The script hashes this bundle into each output manifest.
- `.gitignore` — excludes the default and documented generated-output directories from version control.

The repository intentionally does not include the 15 generated capture bundles, raw JSONL, preview CSVs, or plots. Generate them locally when needed.

## Run

The generator requires Python plus `numpy`, `pandas`, and `matplotlib`.

```bash
python generate_protocol2_scenarios.py --output-dir SYNTHETIC_3PB_Acquisition_V2_1
```

Run from this directory. The destination must not already exist. The generator only produces synthetic files; it does not connect to a device, run the application, or perform software tests.

## Model and interpretation limits

The source curves come from the included OpenModelica model. Protocol timing, sensor noise, calibration observations, clock mismatch, temperature/creep effects, encoder errors, and transport/storage faults are scenario assumptions. The assumed HX711 conversion response is not a measured response of the assembled board and rig.

- Peak evidence is explicitly unverified in every scenario.
- The suggested import mapping is force-only. Screw/shaft movement is not specimen midspan deflection.
- A completed simulated stream is not evidence that a physical run is complete or scientifically valid.
- Incomplete transport or storage cases must remain excluded from a qualified peak/comparison workflow.
- No installed calibration, physical validation, or measured experiment is asserted.

The active physical pilot gate and evidence requirements are in [`docs/sop/Flexure_Pilot.md`](../../docs/sop/Flexure_Pilot.md).
