# Track B — active parallel computational research

Revision E / v1.6, 30 November 2026. **Research planning, not execution.** Generic civilian polymer test specimens only. The SOP company case is separate academic source criticism; do not design or optimize military components or production.

## Purpose

The original research dossier asks whether progressively more complex representations of FDM coupons improve predictive agreement enough to justify their computation cost. The decision to use three-point bending limits the physical campaign, not the computational research portfolio. Preserve the comparison question, the possibility of negative results and the distinction between an elastic prediction and fracture. Do not equate G-code instructions with measured deposited material.

## Model portfolio and priority

| Model/research area | Documented baseline | Priority |
|---|---|---|
| Classical beam calculations | Implemented | P0 shared |
| Analytical shell/infill model | Implemented | P0 shared existing verification |
| Isotropic tensile FEM | Implemented; historical numerical verification | Retain |
| Isotropic bending FEM | Not established | P1 |
| Homogeneous orthotropic FEM | Constitutive helpers exist; production stage not established | P1 |
| G-code-informed spatial material representations | Initial normalized toolpath parser exists; full mapping not established | P1 research |
| VOLCO geometry reconstruction | Researched, not established integrated | P2 |
| filaSim voxel elasticity | Researched, not established integrated | P2 |
| RVE and homogenization | Researched | P2 |
| Cohesive zone, phase-field fracture and creep | Helpers or external references; physical validation unavailable | P3 |

Priorities are for research planning and independent review, not commands to implement or run. A separate owner assignment is required for work. No model is assumed superior; no advanced model is a prerequisite for the required physical evidence. The active flexure protocol remains unchanged.

## Research references

The preserved [original dossier Part 1](Research_Dossier/01_Project_and_Current_Implementation.md), [Part 2](Research_Dossier/02_DOLFINx_VOLCO_and_filaSim.md), [Part 4](Research_Dossier/04_Shortlist_and_Research_Literature.md), [Part 7, sections 20–22](Research_Dossier/07_Interface_Validation_and_Roadmap.md) and [reference catalogue](../reference-implementations.md) describe the original model hierarchy and candidate roles. DOLFINx/PETSc and Gmsh are the existing continuum environment; CalculiX is an independent reference. VOLCO, filaSim, fedoo/fibergen, fenics-constitutive, dolfinx_materials, COMET-FEniCSx and PhaseFieldX remain research references, not necessarily installed or compatible. Preserve licenses and original source provenance. Do not infer new implementation status from this list.

## Evidence and coordination

Track A (E00–E07) owns experiment software, calibration/acquisition gaps, physical evidence and academic exports. Track B (E09–E12) owns computational research review and comparison, with E08 conditional infrastructure. An integrator approves any shared contract changes and schedules resources so measurement and writing are not disrupted. Keep branches separate; preserve the stable reducer and baseline. Before any authorized study, declare intended observables, assumptions, data provenance, independent comparison and relevant limitations. Report numerical evidence, runtime/cost and physical-validation status separately; a synthetic benchmark or published developer benchmark is not an own measurement. Use only appropriate independent evidence for physical claims. Do not present an elastic calculation as a fracture prediction. Record unsuccessful or inconclusive comparisons.

The [pre-hardware test-data policy](Pre_Hardware_Test_Data_Policy.md) permits the owner-supplied Dataverse and Baker published curves to exercise compatible existing generic calculations and fitting in a segregated, non-qualifying test context. Use explicit nominal geometry, proxy and test assumptions where applicable; missing original toolpaths or other necessary inputs remain actual limitations. The archive and its derived results are strictly excluded from the SOP. This does not authorize new model development or establish physical accuracy.

The [active timeline](03_Active_Timeline_and_Milestones.md) preserves the 9 December software and 10 December evidence freezes. Only usable evidence belongs in the SOP; research can continue after submission. See [Prompt C](Codex_Computational_Research_Task_Brief.md) for separately assigned C0–C5 research and bounded implementation stages, with explicit gates in the [execution contract](Execution_Contract.md). No execution is authorized by this document.
