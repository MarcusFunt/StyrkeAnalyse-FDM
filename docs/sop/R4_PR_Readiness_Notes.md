# R4 pull request: scope and operating limits

This branch is a **software-only pre-hardware candidate**. Passing software checks is not evidence that a physical rig, its force or displacement calibration, its safety controls, or a real machine export has been validated. Verify the actual export mapping, channel signs and units, specimen geometry, fixture, calibration records, and supervised pilot separately.

## LAN access boundary

The GUI has no application sign-in. Anyone able to reach it can interact with its exposed application functions and data. A GUI reachable over plain HTTP also does not provide transport confidentiality or server authentication. Use LAN exposure only on a trusted network; loopback binding is the safer default. Do not expose it to the public internet or an untrusted/shared network without a separate access-control and deployment review.

In the documented development setup, the runner is not published as a host port, but it runs as root with access to the Docker socket. GUI requests can reach the runner through application routes. An internal Docker network therefore does not make an unauthenticated LAN GUI a suitable public service. The UUID and SHA-256 fallbacks support browsers on plain-HTTP LAN origins; they do not add authentication or encryption. See [the runtime record](R4_Live_Source_Docker_Configuration_2026-12-02.md) for what was actually checked on the Windows host. A separate Wi-Fi client was not checked in that session. An ESP32 live acquisition endpoint and firmware are not yet implemented.

## Concurrency scope

`JobStore.get` and `JobStore.put` share an instance `RLock`. This serializes reads and writes made through the same `JobStore` instance in one process. It is not a cross-process lock, and separate instances sharing a directory are not protected by that lock. Do not deploy multiple workers or runner processes against the same job directory on the strength of this fix alone. The Windows matrix in the R4 release review is evidence for its stated test configuration, not for untested deployment topologies.

## Diagnostic evidence

The PR preserves the diagnosis, test scripts, logs, exit codes, and summaries. The large preserved pytest temporary archive was inspected and omitted from the final tree; its original revision and SHA-256 are recorded in the [diagnostic README](../../evidence/test-diagnostics/2026-12-02_1110-1140_CET_a0727b0209fa27b5dfce29ea33d7f3565e23a58a/README.md). The original R4 branch retains it. A regular merge would retain the archive in the earlier commits; a squash merge would omit it from main's reachable history. Keeping this small archive is a valid choice and is not, by itself, a release blocker.

The published-data adapter on `feat/published-flexure-data-import` is not part of this branch. Normal mapped CSV input remains part of the flexure workflow. Published provenance is not represented by the current flexure parameter schema; do not identify external published records as laboratory or synthetic records merely to make them pass validation.
