# Flat/upright Orca elastic grid sensitivity

**Verification, not experimental validation.** The same two original project
Orca files were reconstructed independently at 0.05 and 0.10 mm, with the
0.20 mm print layers unchanged. Each reconstruction was reused on 0.40 and
0.50 mm C3D8I meshes under two material cards. All eight paired jobs used
CalculiX 2.23, a 64 mm nominal span, 80 × 10 × 4 mm nominal coupon, the
same idealized fixture, and prescribed 0.35 mm nose displacement.

| Card | Voxel (mm) | FE edge (mm) | Flat (N/mm) | Upright (N/mm) | Upright relative to flat |
|---|---:|---:|---:|---:|---:|
| Isotropic | 0.05 | 0.40 | 33.233 | 31.020 | −6.66% |
| Isotropic | 0.05 | 0.50 | 33.217 | 31.369 | −5.56% |
| Isotropic | 0.10 | 0.40 | 33.213 | 31.168 | −6.16% |
| Isotropic | 0.10 | 0.50 | 33.185 | 31.341 | −5.56% |
| Illustrative orthotropic | 0.05 | 0.40 | 33.137 | 15.559 | −53.04% |
| Illustrative orthotropic | 0.05 | 0.50 | 33.122 | 15.732 | −52.50% |
| Illustrative orthotropic | 0.10 | 0.40 | 33.117 | 15.634 | −52.79% |
| Illustrative orthotropic | 0.10 | 0.50 | 33.091 | 15.719 | −52.50% |

- With FE size held fixed, the largest measured change **in the numerical
  stiffness** when changing voxel pitch was 0.10% flat and 0.49% upright.
  With voxel size fixed, the largest stiffness change from changing FE edge
  length was 0.09% flat and 1.13% upright. This is a two-level check only,
  not proof of convergence or accuracy on a real specimen.
- The assumed across-layer elastic modulus changes the orientation contrast
  much more than either grid setting. This does not identify a real modulus.
  The predicted density difference is also not a measured porosity difference.
- The CSV includes extrema of nodally averaged axial stress over the displayed
  FE surfaces. Changing FE edge length changes some peak magnitudes by over 7%.
  The maxima are not converged; imposed fixture lines are not physical contact.
  Do not treat an extreme node as an interlayer failure criterion.
- For qualitative inspection and comparison, 0.05 mm occupancy with 0.40 mm
  FE remains the conservative default here. The coarse option is a useful
  check for these two dense inputs, not a guarantee for sparse coupons,
  free-form geometry, local stresses, or different boundary conditions.

All cases passed vertical reaction balance (largest reported mismatch
< 0.00002% of the nose force), direct force/0.35 mm stiffness arithmetic,
and replay/summary force consistency. Each matched pair retained the
same original G-code hashes, and each pitch/orientation reused identical
occupancy bytes across the four corresponding solves.

## Repeat the check

Start with the paired CLI in the [research workflow](../../docs/sop/Toolpath_Flexure_Research_Mode.md),
which checks the clean VOLCO source at
`0ea1398a824a5b67df91a4af3bf8775de10fcfbd`. Use the committed
[illustrative request](../../examples/calculix-flexure/synthetic.json). Copy
it for the isotropic card and set `material.e3_mpa` to 3500, alongside a
descriptive `material_source` identifying an isotropic 3.5 GPa control. No
other material values change. Use a fresh output directory for each of the
eight combinations of card, `--voxel-pitch 0.05|0.1` and
`--fe-pitch 0.4|0.5`. Inputs are not redistributed:

| File role | SHA-256 |
|---|---|
| Flat | `ac91ffb46245c3b78da5484e9f3ec958b84dc249bf5e6bda8f79b631928fa610` |
| Upright | `a932bfdaf31718c82ae5257a8873145337f30f2b3d549d228246aedf701fe445` |

Read [real-orca-grid-matrix.csv](real-orca-grid-matrix.csv) as numerical
model evidence only. A different slicer input or material card starts a new
comparison.
