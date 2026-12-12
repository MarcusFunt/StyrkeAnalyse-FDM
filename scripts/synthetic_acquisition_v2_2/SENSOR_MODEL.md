# V2.2 synthetic sensor model

## Purpose and evidence boundary

This model makes the synthetic acquisition fixtures exercise more of the behavior expected from two load-cell channels and their HX711 converters. It is a deterministic-by-seed software fixture, not a probability model of a batch of sensors and not a calibrated model of Marcus's assembled rig.

The exact installed load-cell capacity and identity, excitation voltage, wiring polarity, HX711 boards and RATE/Gain configuration, filtering, mechanical load transfer, mounting, temperature history and noise have not been confirmed by measurement. The values below are explicit assumptions; generated values must remain labeled `SYNTHETIC_NOT_MEASURED`.

## Load-cell assumptions

The generator uses two nominal 20 kg cells. It independently draws each cell's rated output between 0.85 and 1.15 mV/V, corresponding to the TAL220 family's stated 1.0 ± 0.15 mV/V. The generator retains a fixed per-support polarity convention (left positive, right negative) to exercise signed per-cell calibration; this does not assert the installed wiring polarity.

The scenario terms are represented as signed cell-specific values. In the bounded mode they are seeded values within these family-level component limits:

| Term | Assumed component limit | Representation |
|---|---:|---|
| Zero balance | ±0.1% FS | Fixed per-cell count offset converted from an equivalent force |
| Nonlinearity | ±0.05% FS | Signed quadratic error, proportional to squared load fraction |
| Hysteresis | ±0.05% FS branch separation | Symmetric half-separation around the ideal response, scaled by load fraction and loading direction |
| Repeatability | ±0.03% FS | Seeded per-run and per-cycle load-proportional gain residual |
| Creep | ±0.05% FS at 180 s | First-order load-following state, normalized to the declared full-scale value at 180 s |
| Zero temperature coefficient | ±0.05% FS per 10 °C | Independent offset coefficient applied to the declared temperature trajectory |
| Span temperature coefficient | ±0.05% per 10 °C | Independent force-proportional coefficient applied to the declared temperature trajectory |

These are family specification terms, not confirmed values for the exact cells. In `tolerance_corner` scenarios the selected component terms are set to their maximum magnitudes with seeded signs; combining component limits is a stress fixture, not the supplier's combined-error guarantee or a likely cell.

## Creep, hysteresis and repeatability

Creep has a 60 s assumed time constant. At a constant full-scale step, the model reaches the scenario's declared creep limit at 180 s. The state follows current load fraction; after unloading, it decays exponentially toward zero. It therefore changes with the load history rather than adding an unrelated linear drift against wall-clock time.

The hysteresis model retains the last nonzero loading direction. At each load fraction, the rising and falling branches are separated symmetrically by the selected full-scale component term. This is a declared model convention for producing visible loops, not a claim that the supplier's tolerance should be interpreted in this exact way.

Repeatability is represented as a seeded signed per-run gain term and three additional seeded cycle gain terms for the calibration sweep. New seeds create different fixtures; repeating a seed reproduces the signal assumptions. Wall-clock capture/calibration metadata still changes across generator runs.

## Temperature and correlated disturbances

The main capture uses a linear temperature trajectory between each scenario's declared start and end values over the 110 s modeled record. Temperature offset and span effects are separate. A constant-temperature scenario has no thermal drift even though its sensor coefficients are present in the manifest.

The generator includes two additive, hypothetical environmental disturbances: one common to both channels and one independent for each channel. Each is a stationary Gaussianized AR(1) process with a 0.25 s assumed physical correlation time. Its update coefficient is calculated from elapsed time, so moving between 10 and 80 SPS does not change the correlation time merely because the number of conversions per second changed. The default RMS amplitudes are 0.003% FS common-mode and 0.005% FS per channel; scenario stress cases may specify larger values. These amplitudes are fixture parameters, not datasheet specifications or measured rig noise.

The HX711 conversion noise is added independently at each conversion using the datasheet's typical 50 nV RMS at 10 SPS and 90 nV RMS at 80 SPS for the assumed gain-128 channel-A conditions. The voltage is converted to count units using assumed 5 V excitation/AVDD and gain 128. These are typical figures, not a characterization of the actual breakout boards or whole measurement chain.

Analog sensor values are rounded to signed 24-bit integer counts and clipped at the representable limits. The script does not add an assumed mains-frequency ripple or claim a measured digital-filter transfer function.

## Calibration and characterization evidence generated

For each cell, each scenario exports:

1. Ten synthetic unloaded profile-calibration readings.
2. Ten synthetic readings at an exact 2 kg reference mass.
3. A signed profile calibration calculated from the difference between the two sample means.
4. Ten separate synthetic session-tare readings. Their arithmetic mean is exactly the zero stored in the simulated capture context.
5. A three-cycle sensor sweep over 0, 2, 5, 8, 10, 8, 5, 2 and 0 kg, with 10 s per level. The final ten native-rate readings at each level are written as raw observations, model truth and a distinct one-point-calibrated derivative.

Reference mass uncertainty, load placement uncertainty and calibration-operator variation are not modeled. A one-point calibration anchors its reference load by construction; the sweep exposes the illustrative residual away from that anchor.

## Mechanical source and acquisition behavior

Force and support reaction curves remain sourced from the included OpenModelica model bundle. The V2.2 sensor model does not add printed-layer behavior, fracture validation, a physical machine compliance measurement or an experimentally validated peak. The HX711 value is sampled at simulated conversion-ready timestamps; no normal-run digital filter is invented from the datasheet's startup/channel-change settling requirement.

Protocol timing, asynchronous channel phases, clock drift, faults, sequence gaps, raw checksums, force-only metadata and peak-evidence fields remain synthetic scenario behavior. Every capture has `peak_verified: false`. Encoder counts still represent modeled screw travel, not specimen midspan deflection.

## Source limits and next calibration steps

The assumptions are motivated by the [TAL220 family datasheet](https://docs.rs-online.com/5aae/A700000011099073.pdf), [AVIA HX711 datasheet](https://www.ribu.at/mediafiles/datasheets/hx711_english.pdf), and [ams OSRAM AS5600 datasheet](https://www.mouser.com/pdfdocs/AMS_AS5600_Datasheet_EN.PDF). These documents do not identify the installed parts or establish the assembled measurement system's uncertainty.

To replace fixture assumptions with measured ones, identify the installed cells/modules and wiring, record supply/RATE/gain settings, perform supervised traceable per-cell up/down calibrations over the working range, record repeated zero/load cycles and timed holds, and measure stationary raw noise and dynamic step/ramp behavior. Keep those observations separate from synthetic fixtures and SOP experiment results.

