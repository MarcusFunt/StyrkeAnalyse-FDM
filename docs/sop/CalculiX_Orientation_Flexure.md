# Optional CalculiX flat/upright comparison

This research module compares two **generic, dense rectangular laboratory bars**
in small-strain linear elasticity. It is not the physical flexural reducer or a
fracture model and does not change run eligibility. See the [supervised pilot](Flexure_Pilot.md)
and [physical protocol](Flexure_Protocol.md) for what establishes measured strength.

## Run it

With a working CalculiX executable on your path (or pass `--ccx /path/to/ccx`):

```sh
uv run --locked fdm-strength flexure-calculix examples/calculix-flexure/synthetic.json OUT
```

Choose a fresh output directory. In the web app, choose **Bending FEM replay** and
open `OUT/replay.json`. Both orientations use the same deformation amplitude,
coordinate frame and signed longitudinal stress range. Use the slider or Play.
For Blender, see the [replay and CAD attachment guide](CalculiX_Blender_Replay.md).

The command runs both cases without modifying the experimental database, deploy
settings, or active LAN stack. The current viewer loads a result file; it does not
submit a solver job, automatically link a lab run, or perform a solve in the browser.

## Inputs, provenance and limits

- Enter measured coupon dimensions and support span (mm) when available. X is the
  long axis, Y the width and Z the loaded depth. Build-Z maps to coupon Z when flat
  and coupon X when upright. The left/right supports constrain vertical translation;
  two minimal in-plane anchors remove remaining rigid translation and yaw. A
  prescribed line displacement represents the nose. These lines are not contact.
- Supply one sourced, positive-definite engineering-constant card for both cases.
  The example card is entirely illustrative; it is **not** a PLA recommendation.
  Require independent calibration/validation before making numerical claims about
  your print. If you fit parameters to the same curves you show, label it a fit, not
  independent prediction.
- A shared deterministic C3D8I mesh places nodes exactly on both supports and the
  nose line. Reaction sums must balance. The app shows longitudinal normal stress
  averaged at mesh nodes, not a local interlayer fracture threshold. Do not use
  support/nose hot spots as material predictions.
- `summary.json` records simulated stiffness, reactions and the upright/flat ratio.
  `replay.json` contains surface triangles, displacement and stress for both cases.
  Each case contains the original deck, solver log, DAT/FRD outputs and a full-field
  VTU. The manifest hashes the inputs, artifacts, adapter and solver binary.
- The model does not reconstruct G-code or infer bead orientation, voids, plasticity,
  delamination or failure. A toolpath mesh is the next optional model level, not a
  dependency for the current orientation test.

## Drive Blender with a sealed measurement

A currently replayable flexure bundle with a qualified elastic chord, known
flat/upright orientation and matching width, depth and span can be converted:

```sh
uv run --locked fdm-strength flexure-calculix-trace BUNDLE OUT/replay.json flat elastic.csv
```

Pass `--trace-csv elastic.csv` to the Blender exporter. This only replays the
eligible, increasing chord up to the cached reference deflection; it does not run
CalculiX again, extrapolate through the peak, use published references as laboratory
runs, or certify the calibration. Long traces are sampled to at most 4000 keyframes
with both endpoints kept. The command prints source processing ID, solver replay
hash, selected orientation and applied deflection limits for provenance.
