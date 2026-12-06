# SO3A / SOP — Complete corrected execution archive

**30 November 2026 · revision D**

Start with the [active three-point bending workflow](Flexure_Workflow.md), [conditional flexure response analysis](Conditional_Flexure_Response_Analysis.md), [pilot acceptance](Flexure_Pilot.md), and [development log](04_Development_Log.md). The [Revision D execution plan](01_Software_Development_Plan.md), [timeline PDF](03_SOP_Timeline_and_Milestones.pdf) and [SOP synthesis](02_Updated_Research_Dossier.md) document the previous planning baseline. See the [research index](Research_Dossier/00_Index.md), [full review](Research_Dossier/09_Full_Dossier_Review.md), [references](References/) and [agent instructions](AGENTS.md) for wider work.

Revision C retained all original research bytes. Revision D is the corrected working edition: source IDs, split navigation, verification module roles, provenance terminology, and the parallel execution overlay have been reconciled. The earlier archive remains the original-byte reference. The current remote main was inspected at `512a9130e66db0d55cd6c12a38194b8b0ed1d972`; the historical CI success was confirmed at its feature head. No production software was implemented, no tests were rerun, and no new experimental data were acquired.

Friday 4 December is a readiness target; Thursday 10 December is the planned results freeze; Sunday 13 December 14:30 is the official deadline. Maintain the living log in Git, not by modifying archived snapshots.

Verify the immutable Revision D snapshot from this directory. Its manifest describes the archived copies, including the original development log.

```sh
(
  revision_dir=$(mktemp -d)
  trap 'rm -rf -- "$revision_dir"' EXIT
  unzip -q archive/SO3A_SOP_Corrected_Archive_Revision_D_Public.zip -d "$revision_dir"
  cd "$revision_dir" && sha256sum -c MANIFEST.sha256
)
```

**Public-repository edition:** personal identifiers, school contact details and private project access links are removed from the reference material. The full scientific dossier and execution documentation remain included. The private unredacted revision D is retained separately. The redacted assignment copy is for reference only, not the official submission cover.
