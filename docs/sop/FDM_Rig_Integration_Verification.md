# FDM rig integration verification

**Inputs:** PR #20 `937b8fa`, PR #21 `4b908e4`, PR #22 `fcf2a13`, based on `main` `af4c740`. Integration code: `2812c91`. The three source branch refs and `main` were not changed.

## Conflict resolution

- Retain all five development-log sections in order.
- Run both the HX711 phase sweep and the isolated motor scenarios from `run_host_checks.sh`.
- Added a browser check that feeds the actual host-compiled v3 bench hello to the sensor GUI. The GUI names the incompatible firmware, disconnects, sends no commands and cannot start capture.

## Verified locally

- `uv run --frozen pytest -q`: 270 passed, one solver-container test skipped locally.
- `npm test --prefix frontend` and `npm run build --prefix frontend`: 95 unit tests passed; built production assets.
- `bash firmware/blackpill_f401cc/tests/run_host_checks.sh`: 48,000 production sensor-firmware host loop iterations, virtual HX711 timing and dropout checks, and 13 guarded motor scenarios passed.
- PlatformIO compiled both sensor-only targets and the opt-in bench firmware.
- 12 focused Chromium rig tests passed, including independent known masses and tares, simulated startup/homing/contact/missed-step error, asynchronous force plot and export, device reboot and capture integrity, mobile layout and accessibility. Rendered mobile setup, desktop calibration and completed virtual homing were also reviewed visually.

Full Docker-backed verification is separate; local browser checks do not prove physical wiring, real load-cell calibration, stopping distance, or powered operation. Do not use the uncoupled bench firmware on the assembled rig. Encoder correction remains offline, the GUI still has no live motion control, and no board was flashed or deployment changed.
