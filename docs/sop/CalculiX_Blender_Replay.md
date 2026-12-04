# Elastic flexure replay in Blender

The CalculiX replay is a surface animation of a generic rectangular lab specimen.
Blender is a viewer, not a second solver. It reuses the saved nodal displacement
and axial stress and makes the loading nose follow the same deflection. The
included cylinders stand in for unfinished rig CAD; their shape and radius do
not represent simulated fixture contact.

## Generate a scene

Run from the repository root with CalculiX on your path and Blender 4.3 or later
(4.3.2 was tested). The first command computes a synthetic, orientation-paired
example. Use your own validated request file for a different configuration.

```sh
uv run --locked fdm-strength flexure-calculix examples/calculix-flexure/synthetic.json OUT

blender --background --factory-startup --python-exit-code 1 \
  --python scripts/export_flexure_blender.py -- OUT/replay.json flat-bend.blend --case flat

blender --background --factory-startup --python-exit-code 1 \
  --python scripts/export_flexure_blender.py -- OUT/replay.json upright-bend.blend --case upright
```

Open the file, switch to camera view, and use Material Preview or rendered
shading to see stress colors. Use the timeline to scrub the nominal two-second
elastic ramp. Set `--fps` or `--duration-s` to change the default playback. The
exporter will not overwrite a saved scene.

The mesh has two shape keys, **Undeformed** and **Reference deflection**. The
second is driven from zero to one. The point-domain
`axial_stress_ref_mpa` attribute stores the reference longitudinal normal
stress. Its rendered value scales with the same ramp. Blue is compression,
neutral is zero, and red is tension. Both orientations from one input bundle
share the same symmetric stress range, recorded in the scene's
`stress_limit_mpa` custom property. It is not a failure threshold. Geometry is
shown at its actual scale, without multiplying the deflection.

## Replay measured elastic displacement

Supply a CSV with `time_s,deflection_mm` headers to `--trace-csv <path>`. Use
support-relative midspan motion, with the seating reference already handled,
or crosshead travel only after applying a verified fixture correction. Positive
deflection means downward motion. The CSV must contain 2–4000 finite samples with
strictly increasing times and values from zero to the reference deflection.
The first timestamp becomes frame 1. Select the eligible elastic interval before
export; the script refuses out-of-range values and does not infer a fracture
or a correction. With a trace, elapsed time controls duration and
`--duration-s` is ignored.


For a compatible sealed StyrkeAnalyse-FDM reduction bundle, the project CLI
can prepare that CSV with geometry and orientation checks:

```sh
uv run --locked fdm-strength flexure-calculix-trace BUNDLE OUT/replay.json flat elastic.csv
blender --background --factory-startup --python-exit-code 1 \
  --python scripts/export_flexure_blender.py -- \
  OUT/replay.json flat-measured.blend --case flat --trace-csv elastic.csv
```

The exported trace begins at the lower verified chord threshold, not at an
invented zero load, and ends at the earlier of the reference deflection and the
upper chord threshold. Its CSV may therefore begin with an already visibly
deformed specimen. The command reports the source processing ID and solver
replay digest; retain those with the replay and the original evidence bundle.

## Replace the proxy rig with CAD

The replay input uses millimetres. Blender world coordinates are meters
(`1 Blender unit = 1 m`; UI display is set to millimetres). X is the bar's
length, Y is its width, and Z is up. The nominal undeformed bottom is Z = 0.
Import the CAD in meters or convert millimetres to meters before attaching it.

1. Locate the **Rig interfaces - keep for final CAD** collection. The fixed
   empties **Left_Support_Anchor** and **Right_Support_Anchor** are located at the
   support contact centers, halfway across the specimen width, at Z = 0.
2. **Nose_Anchor** locates the undeformed nose at the top-center contact.
   **Loading_Nose** is its animated child and moves only along negative Z.
3. Align the actual CAD contact faces to those origins. Parent the static CAD
   to the support empties as appropriate and the moving CAD nose to
   **Loading_Nose**, preserving the intended placement. Hide or remove
   **Proxy rig - replace with final CAD**, not the locator collection.
4. Save the customized scene under a new name. The exporter generates new scenes
   rather than editing a CAD scene in place. Scripted attachment to a custom
   template is a follow-up once your CAD objects and local origins are known.

## Current boundary

This creates one case per scene. It does not record data, solve toolpaths,
predict fracture, generate a Blender render from every measurement
automatically, or model contact compliance. The same saved reference solution
can be reused for a different eligible deflection trace without rerunning the
solver.

## Show layer lines and switch the stress overlay

Layer lines are anchored to the undeformed mesh's print axis and deform with
the surface. In an exported scene, select **Specimen**, then use **Object
Properties → Custom Properties** to switch **show_stress_map** and
**show_layer_lines** independently. Choose **Material Preview** or render to see
the material; solid viewport shading does not display the shader. Turning a
display layer off leaves the shape key, nose motion, and physical units intact.
Pass `--no-stress-map` to export a scene with the stress overlay initially off.

Without G-code, Blender shows illustrative 0.2 mm layer spacing; the browser's
separate **Layer guides** checkbox shows illustrative 1 mm guides. Neither
claims to show the specimen's actual layer heights. For commanded planes from
your own files, record a zero bed datum and use clean, planar single-coupon
G-code without a raft or separate structures that change the printed height:

```sh
uv run --locked python scripts/flexure_layers.py OUT/replay.json layers.json \
  --flat-gcode flat.gcode --upright-gcode upright.gcode
blender -b --python-exit-code 1 --python scripts/export_flexure_blender.py -- \
  OUT/replay.json flat-layers.blend --case flat --layers-json layers.json
```

Only positive planar deposition positions define layer planes. Travel and
Z-hops do not. This draws commanded layer boundaries on the smooth FE surface;
it does not recover the outline, bead-by-bead geometry, actual layer bonding,
or stresses between layers. The profile includes the source G-code SHA-256.

## Render a paired MP4

With Blender and FFmpeg on PATH, run:

```sh
uv run --locked python scripts/render_flexure_comparison.py \
  OUT/replay.json bending-comparison.mp4 --control both --motion-scale 4
```

The two chapters show the coupons under equal deflection and under equal force.
The latter caps the applied force at the lower reference reaction, so neither
coupon is extrapolated past its FE reference deflection. Loads, displacements
and stresses use the same normalized solution as the original scene. Both panels
use a fixed signed MPa legend and the graph moves with their current values.
Geometry is true scale by default; a non-unit `--motion-scale` is clearly
labelled and never changes the reported values.

A standalone MP4 has no interaction. Use `--no-stress-map` to render a layers-only
film, or toggle the overlays interactively in the .blend file and in the viewer.
Supply `--flat-gcode` and `--upright-gcode` on the film command to show commanded
layer planes rather than illustrative ones. The renderer does not overwrite an
existing video. The plotted loading and unloading are a synthetic elastic cycle,
not measured machine timing or post-failure behavior.

## Background variants for the studio comparison scene

For a comparison scene containing the "Continuous studio sweep" mesh, render a
single matched preview or write a new scene with a different studio sweep.
The original file and sequences are not overwritten. Use a fresh output directory
for subsequent animation renders; never mix different backgrounds in one sequence.

```sh
blender -b comparison.blend -t 4 --python-exit-code 1 \
  --python scripts/preview_flexure_backdrops.py -- preview-directory 85
blender -b comparison.blend --python-exit-code 1 \
  --python scripts/apply_flexure_backdrop.py -- porcelain comparison-porcelain.blend
```

Porcelain gives the fixture more separation on a light report page; graphite
keeps a subdued dark theme. The material changes the indirect light, not the
camera, fixture, sample deformation, stress field or simulation inputs.
