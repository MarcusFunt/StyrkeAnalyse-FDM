# Revision E v1.5 — targeted planning disposition

Documentation-only response to the final planning review. F01–F05 are retained as software findings; no code fixes performed. F06–F18 are addressed at documentation level only; execution and verification pending.

| ID | Disposition / owner |
|---|---|
| F01 | Test origin/context gap; A1/A4/A5, no shared schema change without review |
| F02 | GUI feature gaps; A5 with A4 realistic exercise |
| F03 | Raw calibration/acquisition absent in flexure path; A2/B0–B5 |
| F04 | Shared displacement unit/sign limitation; A1/A2/B1 |
| F05 | JSON exact bytes vs canonical metadata; A5/A7 |
| F06 | B0–B5 staged contracts, acceptance and explicit implementation gate |
| F07 | C0–C5 staged research/implementation, bounded authorization and stopping conditions |
| F08 | A0–A9 separate execution prompts; original coverage retained |
| F09 | Dependency table in Execution_Contract.md |
| F10 | Shared interfaces and approval gate in execution contract and B1 |
| F11 | Parallel resource and branch ownership rules |
| F12 | Shared definition of done and individual stage acceptance |
| F13 | Explicit implementation permissions, escalation and no automatic merge |
| F14 | Bounded stages, focused fixes, precise handoff and stopping rules |
| F15 | Stage_Progress_Ledger.md and append-only development log |
| F16 | Branch ownership, integration order, regression and rollback rules |
| F17 | Mandatory measurement/academic path vs optional research |
| F18 | R01–R38 crosswalk, preserved 52-item ledger and A9 individual reconciliation |

Planning closure is not implementation closure. Remaining decisions: actual hardware interface, approved B1 contract, C2+ bounded research authorization, resource availability and physical calibration/pilot. A0 can be assigned immediately; later gates remain explicit. No physical measurements, tests or code execution performed. No archive or history altered.

## v1.6 dataset planning addendum
F01/F02/F04/F05 remain source gaps; D01–D05 assigned, not fixed: D01 native units-row/lineage (A1/D1), D02 external origin/context (A1/A4/D2), D03 conditional geometry/unknowns (A3/D2/D3), D04 grouping (A6/D4), D05 speed/preload (A2/D1/D2). D7/A9 reconcile affected regressions. Prior F06–F18 planning dispositions and historical evidence unchanged. See [D plan](Dataverse_Integration_Plan.md) and [contract](Dataset_Integration_Contract.md).
