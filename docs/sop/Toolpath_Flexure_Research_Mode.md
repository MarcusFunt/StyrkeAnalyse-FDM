# Toolpath-based three-point bending (research mode)

Use this mode to ask whether the **commanded deposition geometry** changes elastic stiffness
or local stress. It is not a measured model of the printed part and does not predict
yield, layer separation, or break force.

## Starting with the two Orca files

From the repository environment, with CalculiX installed and a separate, clean
[VOLCO checkout](https://github.com/FullControlXYZ/volco/tree/0ea1398a824a5b67df91a4af3bf8775de10fcfbd),
install VOLCO's Python dependencies in a dedicated environment. Use the same
two versions of the sliced coupon that will actually be printed.

```sh
python scripts/solve_orca_toolpath_pair.py examples/calculix-flexure/synthetic.json \
  flat.gcode upright.gcode run-toolpath \
  --volco-root /path/to/volco --volco-python /path/to/volco-env/bin/python --ccx ccx
```

The example material card contains **illustrative** engineering constants. Replace it
with a traceable card before comparing to physical results. In the GUI, open **Bending
FEM replay → Replay JSON** and select `run-toolpath/replay.json`; this opens a local
result and does not start a solver job. The same replay contract supports Blender.
Compare both orientations at equal displacement in the browser; use the force slope
to compare at equal load only within the model's small-deflection range. Stress is
signed global axial stress, not contact pressure or layer-interface stress.

The direct adapter intentionally accepts the SOP's single tagged 80 × 10 × 4 mm
Orca coupon, 0.20 mm fixed layers, 1.75 mm filament, absolute XYZ and relative E,
and planar linear deposition. Brim, skirt, supports and travel are excluded. Arc,
variable-layer, and generic multi-object files are not supported. The coupon Y axis
is preserved; upright printer Z becomes coupon X and negative printer X becomes
coupon Z. Resin or other reconstruction inputs are not inferred.

## What changes in the solver

The optional mapper fills a nominal envelope on a **0.05 mm** deposition grid using
VOLCO's classes and an explicitly modified local filling rule; this is not the
unmodified VOLCO solver. The CalculiX mesh is a separate **0.4 mm** C3D8I mesh.
A cell below 15% occupancy is omitted; retained cells scale every Young and shear
modulus to the nearest 2.5% solid fraction, retaining the supplied Poisson ratios
and material axes. Voids and distributed material therefore affect the stiffness
matrix, not only the picture. The 0.4 mm homogenization cannot resolve every bead
or its bond. The surface shown is the FE mesh, not a tube render of the toolpath.

The model rejects a disconnected coarse specimen and fixtures without adequate
occupied width. Fixtures are idealized displacement/support lines rather than
roller contact. Each solve checks vertical force balance and the imposed nose
displacement. The output contains `summary.json`, `manifest.json`, the CalculiX decks
and logs, and per-case `field.vtu` with local solid fraction and nodal results.
The manifest and summary record input/grid hashes, scaling data and tool versions.

To reuse independently generated occupancy, run `fdm-strength
flexure-calculix-toolpath --help`. The inputs are binary `.npy` arrays in coupon XYZ
over the nominal envelope and per-case JSON sidecars with `input_sha256`,
`deposition_variant`, `voxel_mm` and `bed_basis`. Both sides must use the same
geometry method and pitch. The source link does not independently authenticate
an externally supplied reconstruction; the direct command produces both together.

## Verification and validation

The actual SOP G-code pair at 0.05 mm occupancy / 0.4 mm FE pitch produced
97.69% / 92.33% modeled fill within the coupon envelope (flat / upright). With
the **illustrative** material card, the model predicted **33.14 / 15.56 N/mm**
(11.60 / 5.45 N at 0.35 mm nose displacement). These are not measurements; an
assumed across-layer modulus in the example card already favors flat as printed.

A synthetic cavity with the same isotropic base material reduces stiffness in an
actual CalculiX solve. This checks that material omission enters the calculation.
It does not demonstrate superior experimental accuracy. The meaningful next
check is to compare the solid, isotropic toolpath and calibrated orthotropic
predictions against the same fitting interval on held-out flat/upright rig curves.
Only then evaluate whether separate interface or fracture data justify a failure model.

### Geometry versus material: matched control checks

All results below use the same nominal span (64 mm) and imposed nose displacement
(0.35 mm). The solid control uses the same 0.4 mm FE grid and fixture constraints.

| Modeling input | FE edge length | Flat (N/mm) | Upright (N/mm) |
| --- | ---: | ---: | ---: |
| Fully solid, isotropic 3.5 GPa control | 0.40 mm | 33.95 | Same geometry and isotropic material |
| 0.05 mm occupancy, same isotropic 3.5 GPa material | 0.40 mm | 33.23 | 31.02 |
| 0.05 mm occupancy, illustrative orthotropic card | 0.40 mm | 33.14 | 15.56 |
| 0.05 mm occupancy, illustrative orthotropic card | 0.50 mm | 33.12 | 15.73 |

With the isotropic card, the two reconstructions differ by **6.7%** in stiffness
relative to flat. With the illustrative orthotropic card the difference is
**53.0%**: most of that larger gap comes from the material assumption, not the
toolpaths alone. The 0.4/0.5 mm FE comparison changes predicted stiffness by
about 0.04% flat and 1.11% upright. This is a grid-sensitivity check for stiffness,
not convergence of peak stress, an experimental accuracy claim, or failure validation.

A complete [two-level grid and material audit](../../evidence/toolpath-grid/README.md)
records all eight real-Orca paired runs and their machine-readable results.
The tested voxel and FE settings contribute much less to the stiffness
contrast than the change to assumed material constants. Local stress extrema
are appreciably more grid-sensitive and are not validated.

In the replay, **Compare at → Equal load** moves both virtual loading noses
independently at the same reaction. The largest common load is the smaller
reference load (5.446 N for this example); the display never extrapolates either
case. The comparison still allows **Equal displacement**.

### Match the elastic interval before collecting a comparison

For the nominal 64 mm span and 4 mm loaded depth, the SOP's 0.05% to 0.25%
nominal strain chord corresponds to **0.08533–0.42667 mm** by
`δ = ε L² / (6 h)`. The 0.35 mm example replay is useful for showing elastic
behavior, but only covers the lower part of that chord. The replay now shows
the nominal interval and flags partial coverage. A nominal 0.45 mm request
covers the full interval for these dimensions and remains inside the elastic
model's allowed displacement range. Neither the request nor the badge
qualifies a lab chord.

Before comparing against held-out rig curves, record the actual loaded depth
and span per specimen, fixture and displacement reference, and freeze the
geometries, material inputs and fitting/validation split. Use independently
qualified, support-referenced displacement; never substitute uncorrected
crosshead travel for specimen deflection. The idealized top displacement line
and a real sensor on another surface need separate equivalence evidence.
Score predicted and measured **force change over the same displacement
interval**, rather than assuming an absolute contact zero agrees. Do not mix
an overlap-only comparison with a full-chord stiffness, or use these fits to
infer breaking load.

## Optional GUI background solve

On a checkout with the paired-solver stage, **Bending FEM replay → Run a new
toolpath simulation** accepts the two original files and a material/fixture request
JSON. Start with `examples/calculix-flexure/synthetic.json` only for a demonstration,
or use traceable parameters for analysis. The GUI seals the original bytes and
the project runner records an immutable attempt. The FEM jobs are queued separately
from laboratory reduction. After a reload, **Follow attempt** opens or follows the
saved attempt independently of the original browser session. **Download verified
replay JSON** saves the exact replay used in the viewer.

The optional image is `styrkeanalyse-fdm:toolpath-flexure`. From a clean checkout
on the runner host, build it with the current source revision and lock hash:

```sh
docker build -f docker/toolpath-flexure.Dockerfile -t styrkeanalyse-fdm:toolpath-flexure \
  --build-arg GIT_COMMIT="$(git rev-parse HEAD)" --build-arg GIT_DIRTY=false \
  --build-arg FDM_DEPENDENCY_LOCK_SHA256="$(sha256sum uv.lock | cut -d ' ' -f1)" .
```

The optional stage runs without network and with a fixed CPU, memory and time
budget. The job bounds each original G-code to 2 MiB. If the optional solver is
unavailable, the replay page still opens local JSON and the data-reduction workflow
does not depend on the simulation image. For VTU, solver deck and complete field
files, use the direct workflow above.

Use the **isotropic control card** to keep the elastic constants identical between
orientations. Use the **illustrative material card** to demonstrate the additional
effect of a lower across-layer modulus. Neither is measured PLA. The voxel and
finite-element cell sizes can be swept separately. Keep the selected material,
fixture and original two G-codes unchanged during a grid-size comparison.

New replays store the entered elastic constants, software version, grid sizes
and (for toolpath runs) the original G-code hashes. The replay's **Simulation
inputs and provenance** panel shows the material source and the elastic inputs
aligned with the loading span. Earlier replays still work but lack that evidence.

### Optional Docker canary

The Docker canary has no external data dependencies beyond the pinned solver
installation. It generates two straight-road coupons, submits the paired stage
through the real runner's Docker executor and checks sealed output provenance.
After building the image above:

```sh
FDM_TOOLPATH_FLEXURE_TEST_IMAGE=styrkeanalyse-fdm:toolpath-flexure \
  uv run --frozen pytest -q tests/test_toolpath_flexure_container.py
```

This verifies the container wiring and an end-to-end elastic result using
invented inputs. It does not replace the real-coupon numerical check or validate
measured PLA stiffness.
