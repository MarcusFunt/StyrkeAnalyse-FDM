# Synthetic 3PB acquisition scenario generator V2.2

This standalone generator creates protocol-2-shaped synthetic three-point-bending acquisition records for StyrkeAnalyse-FDM. Every generated reading is simulated; the fictional device identifier and outputs are not physical captures, calibration evidence, or SOP experiment results.

V2.2 preserves the bundled OpenModelica force/support-reaction curves and adds independently seeded load-cell realizations, history-dependent sensor behavior, correlated disturbances, explicit session-tare evidence, and a multi-level calibration characterization sweep.

## Included source

- `generate_protocol2_scenarios.py` — deterministic scenario definitions and acquisition-record generation.
- `SENSOR_MODEL.md` — assumptions, equations, source limits and interpretation.
- `source_model_bundle.zip` — the OpenModelica model, generation source and log, and the three synthetic force/support-reaction truth curves required by the generator. The script hashes this bundle into each output manifest.
- `.gitignore` — excludes generated-output directories from version control.

The repository intentionally does not include the generated capture bundles, raw JSONL, preview CSVs, calibration sweeps, or plots. Generate them locally when needed.

## Run

The generator requires Python plus `numpy`, `pandas`, and `matplotlib`.

```bash
python generate_protocol2_scenarios.py --output-dir SYNTHETIC_3PB_Acquisition_V2_2
```

Run from this directory. The destination must not already exist. The generator only produces synthetic files; it does not connect to a device, run the application, or perform software tests.

The bundle contains 17 protocol-shaped scenarios. Each includes separate raw capture data, Modelica truth, per-cell calibration observations, a session tare record, and a three-cycle 0–2–5–8–10–8–5–2–0 kg sensor sweep. Each sweep dwells 10 s at every level and exports the final ten readings from each of the two channels at that channel's assumed sample rate.

## Model and interpretation limits

See [the sensor model and its assumptions](SENSOR_MODEL.md). In brief, the model uses seeded independent channel coefficients, first-order creep and recovery, loading/unloading hysteresis, repeatability variation, a declared temperature trajectory, stationary correlated disturbances and integer-count quantization. The sensor family limits and converter assumptions do not establish the behavior of the installed rig.

- Peak evidence is explicitly unverified in every scenario.
- The suggested import mapping is force-only. Screw/shaft movement is not specimen midspan deflection.
- A completed simulated stream is not evidence that a physical run is complete or scientifically valid.
- Incomplete transport or storage cases must remain excluded from a qualified peak/comparison workflow.
- No installed calibration, physical validation, or measured experiment is asserted.
- A seeded envelope is a reproducible fixture, not a population distribution or expected-performance estimate.

The active physical pilot gate and evidence requirements are in [`docs/sop/Flexure_Pilot.md`](../../docs/sop/Flexure_Pilot.md).

