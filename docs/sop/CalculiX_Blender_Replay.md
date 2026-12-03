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
