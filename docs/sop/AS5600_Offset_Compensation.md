# AS5600 off-center magnet: offline compensation trial

A mechanically fixed, slightly eccentric or tilted magnet can introduce an angular error that repeats with shaft position. A curve can remove the repeatable part, not slip, changing air gap, intermittent field failure, screw backlash, or fixture compliance.

## Center it mechanically first

Use a diametrically magnetized magnet, keep it flat and firmly located, and center the IC on the rotation axis (not just the breakout outline). A removable locating jig and adjustable board mount make this easier. With the driver disconnected, hand-turn the shaft through a complete revolution and watch the magnet validity. The AS5600's MD, ML and MH bits flag field conditions; AGC may help find a good operating gap, but neither proves angular accuracy. The vendor cites 0.25 mm axis displacement for its **6 mm** magnet example; do not transfer that tolerance to a different magnet or gap. See the [AS5600 datasheet, Application Information](https://prod-parts-data.s3.amazonaws.com/AS5600-ASOT/datasheet/1_AS5600-ASOT-Osram-datasheet-116051199.pdf#page=33) and [evaluation kit guide](https://look.ams-osram.com/m/4f8342513a447495/original/AS5600_UG000254_2-00.pdf).

## Record an independent reference

Use an independent shaft-angle reference, e.g. a careful indexed fixture or separate calibrated encoder, directly on the same shaft in the final mounting. A printed index disc can screen for a large error but may be too coarse to support smaller corrections. Use the same angle convention as the increasing raw count, a stable reference datum and the same mounting for all runs. Record static raw angles and the magnet status at roughly 15° intervals over one revolution, clockwise and counterclockwise, and repeat **both** in separate check runs. Minimum gate: 12 distinct reference angles and no gap over 45° per turn. Record the reference uncertainty; do not invent a value. Commanded motor steps, UTM travel or a second shaft position inferred from the same AS5600 are not independent angular references.

A calibration CSV has this header:

```csv
split,run,direction,raw_count,reference_deg,status
```

Set `split` to `fit` or `check`, give each physical turn a distinct `run` ID, and use `cw` or `ccw`. Use the 0–4095 **RAW ANGLE** register values and integer STATUS (e.g. decimal 32 or hex 0x20 for the nominal field). Avoid programming OTP. Keep the date, reference description, uncertainty and fixed mounting conditions with the source record.

From an environment with this project and NumPy installed:

```sh
python -m fdm_strength.encoder_compensation fit measured_turns.csv profile.json \
  --device-id BOARD_ID --mount-id MOUNT_ID --reference REFERENCE_ID \
  --reference-uncertainty-deg VALUE --max-residual-deg VALUE
python -m fdm_strength.encoder_compensation apply profile.json capture.json corrected_angles.csv \
  --mount-id MOUNT_ID
```

Choose the residual budget from use-case needs, not the desired pass/fail outcome. The tool fits a constant plus the first two periodic harmonics on the fit runs only. It rejects invalid field or poor angular coverage, disqualifies a nonmonotone/strong fit, and requires every held-out turn to improve RMS by more than the stated reference uncertainty and not worsen maximum error. The maximum **pointwise residual at sampled angles** plus the stated reference uncertainty must fit `--max-residual-deg`.

Relative travel uses the difference between two shaft angles, not either angle alone. Each held-out turn reports the RMS and worst relative error across all distinct pairs of observed endpoints, and the maximum gap between the sampled reference angles. For a relative-angle requirement, add `--max-relative-residual-deg VALUE`; the worst sampled relative error plus **twice** the stated reference uncertainty must fit that separate budget on every held-out turn. Without this option, there is no relative accuracy gate even when the pointwise fit passes. Neither check estimates errors between observed reference angles, establishes an uncertainty distribution, nor covers dynamic motion, direction changes between turns, or downstream travel. Refit an older profile to get these diagnostics. The program writes a diagnostic profile even when rejected; rejected profiles cannot be applied.

Application verifies a completed protocol-2 export's exact JSONL checksum, summary counts and intact storage flags, raw sequence and timing, transport-loss and formatting counters, board, and encoder datum. Normal 32-bit sequence and clock rollover are allowed, but a loss-counter increment across rollover still represents loss. Valid protocol-2 hello frames, if present, must agree with the captured firmware and device. A validly framed sample with unavailable encoder position keeps a blank corrected value; missing frames or contradictory evidence reject the entire correction. The same manually identified mount must still be in use.

`apply` writes a new offline CSV and an adjacent `corrected_angles.csv.manifest.json`; existing files are never overwritten. Keep and share both outputs together. The manifest binds the exact CSV to the native capture ID, complete capture hash, raw JSONL hash, device and firmware, calibration mount and exact profile/input hashes, profile schema, algorithm and software source fingerprint, and the command with portable file basenames. Hashes verify byte consistency, not experimental validity. Preserve the hashed capture, profile and calibration CSV separately.

The tool corrects **relative shaft angle** using the periodic error at both the start and end angles, so an exact turn still counts as a turn. It does not change any original export, live position, firmware, homing, or scientific reduction and does not convert crosshead travel into specimen deflection. Moving or replacing the magnet or board requires a new calibration.

The use of installed-reference calibration is supported by [NIST's in-situ encoder study](https://www.nist.gov/publications/simple-method-high-precision-calibration-angle-encoder-using-electronic-nulling) and [PTB's discussion of Fourier error separation and eccentricity](https://publica.ptb.de/resources/show/30783). They support the metrology approach, not the accuracy of this AS5600 installation. This prototype was tested on synthetic software fixtures only.
