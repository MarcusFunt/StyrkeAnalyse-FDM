# V3 synthetic acquisition (13 December 2026)

**SYNTHETIC_NOT_MEASURED.** This is a reduced-order fixture, not a physical experiment or a validated OpenModelica/FEM model. It reuses V2.2 protocol and calibrated sensor simulation; original scenarios remain unchanged. The V3 truth is generated independently of the bundled Modelica truth.

## Run

```powershell
python generate_physics_scenarios_v3.py --output-dir SYNTHETIC_V3 --replicates 5
```

Use a new directory outside the laboratory raw-data archive. `--truth-only` skips protocol captures. Five replicates produce 21 specimen curves and seven full protocol-shaped captures (first replicate of each group, both 10/80 SPS for the first two). All truth files, raw captures and metadata have explicit synthetic provenance, and peak verification is false.

## Mechanics and assumptions

A displacement-controlled beam model uses k = 3 E I L / (a^2 b^2) and F_peak = sigma Z L / (a b), where a and b are the distance from the load point to the supports. For central loading these reduce to familiar 3PB expressions. Reactions sum to the applied force. A cubic prepeak law reduces tangent stiffness, series frame compliance and exponential seating add travel, and postpeak force decays with assumed fracture and residual-bridging time constants. For eccentric load the modeled specimen displacement is at the load point, not necessarily midspan. The model uses a 250 N nominal force stop for a separate 6 mm hypothetical specimen; this does not certify any hardware cutoff. Unloading/retraction are simplified, not a viscoelastic constitutive model.

Literature priors, as transcribed in SOP Space's FDM-bending literature page:
- Reverte et al. 2020, DOI 10.3390/ma13081924: flat/upright nominal strengths 55.6/21.3 MPa, moduli 2090/1910 MPa and reported spreads.
- Buss et al. 2026, DOI 10.3390/jmmp10010021: 50% cubic X/Z strengths 28.12/11.12 MPa with reported SD; moduli are illustrative assumptions, and X/Z labels are not automatically equivalent to the local flat/upright.
- Dunaj et al. 2020 DOI 10.3390/ma13092125: solid FDM strength/modulus prior for the separately labeled hypothetical thick load-limit case, not a reproduction of their geometry.

Geometry variation, strength/modulus correlation, frame stiffness, seating, fracture behavior and response time constants are assumed, not estimated from this machine. Positive lognormal draws are reproducible by seed. The sensor input columns add a hypothetical first-order response (80 ms at 10 SPS and 12 ms at 80 SPS) and small drive-related ripple; this is not a datasheet-derived HX711 filter. Exact HX711 dynamics require a physical step test. The acquisition settings use a 5 ms starting phase difference and 250 ppm relative clock drift; nominal timing and 80 SPS captures are not a controlled filter-only comparison because their timing and noise also differ. A strict-pair maximum can substantially underrepresent truth when no valid pair is available near a peak. Keep force-only import mapping; encoder displacement is not specimen deflection.

## Checks and run

The generator checks finite and strictly ordered truth data, reaction balance, nonnegative displacement and force, cap compliance, final unloaded force, and consistency of modeled peaks; capture checks include raw SHA-256, explicit synthetic origin and unverified peaks. On 2026-12-13 the full 21-curve / seven-capture generation completed successfully on Marcus_Computer. No physical validation, full repository CI, or live device operation was performed.

Output directory: D:\SO3A_3PB_Analysis\OpenModelica_3PB\enhanced_synthetic\SYNTHETIC_V3_20261213
