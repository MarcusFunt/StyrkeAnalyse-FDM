# CalculiX orientation flexure and replay

Base: `main` at `daba3de`. Scope is generic dense rectangular coupons only. Keep the experimental reducer unchanged. Do not treat computed elastic stress as failure prediction.

1. Define a versioned input for measured length, width, depth and span, one independently sourced or explicitly illustrative material card, and a small positive imposed nose deflection. Require stable orthotropic constants. Prove geometry, axis orientation and invalid-input handling with tests.
2. Generate one mesh and two CalculiX decks, differing only in the material axes. Use support lines and minimal rigid-body constraints. Read reactions plus whole-mesh deformation and longitudinal stress. Verify a real isotropic benchmark against beam theory, equilibrium, and the symmetry of the two isotropic runs; verify a directional ratio and a two-mesh comparison.
3. Export solver evidence, a common replay artifact, and a CLI entry. Make the replay available in the existing browser GUI, and supply a headless Blender script with replaceable rig proxies and deformation/force playback. Leave final rig CAD and automated measured-run association for the next milestone; the research run is unrelated to measurement qualification.
4. Verify the full Python and frontend suites, real CalculiX output, and Blender when available. Record environment, tests and open limits in the append-only SOP development log. Push the new branch only.
