# Pre-hardware published-shape acquisition rehearsal

This optional branch workflow uses transformed Harvard PLA source curves and the
existing simulated two-channel acquisition path. It does not connect to hardware
or change the default application. Source orientation is unknown: applying a
source curve to a flat or upright assumed specimen is scenario construction,
not evidence of an orientation-specific failure mode.

Generate in a new directory:

```powershell
$python = 'D:\SO3A_3PB_Analysis\.venv\Scripts\python.exe'
$library = 'D:\SO3A_3PB_Analysis\OpenModelica_3PB\enhanced_synthetic\SYNTHETIC_V4_20261213\PUBLISHED_training_shape_library.json'
& $python generate_prehardware.py --shape-library $library --output-dir <new-folder> --rate 10 --clock-profile aligned
& $python verify_v41_captures.py <new-folder>
```

Add `--clock-profile drift` for the separate illustrative converter phase and
clock mismatch stress. Nominal 10 and 80 SPS are available; noise, converter
response, drift and fixture behavior remain assumptions, not measured hardware
characteristics. Do not equate 80 SPS with verified peak fidelity.

`readings/` preserves device timestamps, each channel's raw signed counts,
calibrated channel force and strict paired total. A held channel value is not
a fresh conversion: consult the new/valid flags. A blank total is an ineligible
pair, not zero. The black dots on the overview are valid paired observations;
missing intervals are not connected. Individual channel lines show newly
acquired observations. The zero-load figure deliberately zooms a small range;
its vertical scale should not be confused with the full-force plot.

`captures/` contains original protocol-shaped capture JSON, raw JSONL,
force-only strict trace, calibration/tare and characterization, and a separate
truth view. `model_truth/` contains compressed mechanical truth. The manifest
retains source/library hashes and limitations; the source shapes came from
different equipment and remain transformed effective travel shapes. The
initial elastic anchor, target strength, frame compliance and tail time-scaling
are assumptions. A source stopping under load does not establish fracture; the
plot's later drop includes assumed test retraction after the source ends.

Run the branch preflight/reducer rehearsal in an environment containing this
repository's Python dependencies:

```powershell
python scripts/synthetic_acquisition_v2_2/rehearse_prehardware_analysis.py <new-folder>
```

The optional rehearsal uses synthetic specimen metadata; it is not a browser,
firmware or physical hardware test. A force-only capture cannot establish
specimen deflection or flexural modulus. Unverified peaks remain unqualified.
