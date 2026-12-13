# Optional V4.1 curve-to-acquisition scenarios

This branch-only entry point joins the existing V4.1 orientation-conditioned,
summary-anchored plant to the V2.2 protocol-shaped acquisition simulator.
It does not replace the original generators or change the default application.
All outputs are SYNTHETIC_NOT_MEASURED. No hardware connection is made.

From this directory, with the SO3A Python environment:

```powershell
& 'D:\SO3A_3PB_Analysis\.venv\Scripts\python.exe' generate_v41_acquisition.py --output-dir <new-empty-path> --orientation both --mode all --rate 10
& 'D:\SO3A_3PB_Analysis\.venv\Scripts\python.exe' verify_v41_captures.py <new-empty-path>
```

The output path must not exist. Use `--rate both` to simulate both 10 and 80
SPS or select `--mode` and `--orientation` for a smaller run. A capture
retains a protocol-shaped JSON, raw JSONL, strict force-only CSV preview,
calibration/tare records and a separate model-truth CSV. The run manifest links
capture summaries to the corresponding compressed mechanical truth by SHA-256,
and records the generator source hashes and assumptions. Seeds are recorded.
Capture timestamps are wall-clock metadata, so complete output bytes are not
promised to be reproducible even though the mechanical scenario is seeded.

Six explicitly selected coverage scenarios: abrupt break, gradual softening,
partial break, progressive delamination, plateau then break, and stopped under
load. Both orientations may use every mode: they are not assigned empirical
probabilities or assumed to be characteristic of a print orientation.
A simulated force cap may stop a case before its requested event; the manifest
records this as `load_limit_before_scenario`. The tail is hypothetical and
modeled retraction is distinct from the period stopped under load.

The V4.1 pre-peak model uses published group summaries, an assumed interpretation
of reported yield and a constructed elastic anchor. It is not a recorded source
trace. V4's earlier normalized shape scores align curves using each observed
peak and apply to that V4 evaluation, not this V4.1 generator or predictions of
absolute force, displacement, orientation effects or failure kinetics. External
transfer results were mixed. None of the modeled mode frequencies, sensor
response, or performance has been validated against the installed rig.
The inherited sensor response contains an assumed lag and ripple; it is not a
measured HX711 transfer function. Encoder travel is not specimen deflection.
Peak observability remains unverified. For physical prediction, freeze
assumptions before evaluating separately held-out physical specimens/batches.

`verify_v41_captures.py` invokes the branch's existing force-only capture
verification on each generated JSON, trace and sidecar. Passing establishes
compatibility with that verification code at this branch's revision only; it
does not mean that the browser, firmware, physical rig, or empirical material
behavior has been validated.
