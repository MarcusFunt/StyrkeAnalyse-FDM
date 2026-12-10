# STM32F401 Black Pill sensor-only load-rig firmware

**Wiring change: move the TMC2209 ENN signal wire from PA6 to PB0.** No other signal moves. Leave PA6 disconnected from ENN; STM32F401 ROM boot mode assigns PA6 to SPI1 MISO. Keep an ENN-to-3.3 V VIO pull-up (for example 10 kΩ if none is already present); verify the actual carrier holds ENN high when the MCU pin is high impedance. The software does not prove a safe physical startup. Keep motor VM completely disconnected during bring-up, flashing and reset, and do not install a motion-enabled image on this basis.

This image never asserts ENN or emits a STEP edge, and it has no arm/move commands. PB12 is only a software status input that latches a flag until reset. Lower-endstop input PB1 is diagnostic only. It is not a hardware emergency stop. Powered motion, travel/force interlocks, motor current, physical stop behavior and the mechanism's response to loss of holding torque are not qualified.

## USB-C

Use a known data cable and power the Black Pill only from USB-C. Leave the external 5 V header unwired. From the repository root:

```sh
pio run -d firmware/blackpill_f401cc
pio run -d firmware/blackpill_f401cc -e blackpill_f401cc -t upload
```

The first command builds both targets only. Use upload only with a verified Black Pill F401CC and motor VM disconnected. ROM DFU: hold BOOT0, tap NRST, release BOOT0, verify that the DFU device enumerates, then upload and reset into application CDC. If DFU is unavailable, the `blackpill_f401cc_stlink` environment uses SWD; do not parallel a programmer's power output with USB. Enumeration, actual boot pin states, and a physical flash must be verified on your board, not inferred from a compile.

| Board header | Signal | Check |
| --- | --- | --- |
| PB8 / PB9 | Left HX711 DOUT / PD_SCK | Separate converter and timestamp; channel A, gain 128. |
| PB13 / PB14 | Right HX711 DOUT / PD_SCK | Read the physical RATE strap; not controlled from firmware. After any boot or recovery, wait for valid settled readings. |
| PB6 / PB7 | AS5600 SCL / SDA | 3.3 V pull-ups and defined DIR per actual module; no OTP writes. |
| PB15 / PA1 / **PB0** | TMC2209 STEP / DIR / ENN | STEP held low, DIR not driven for motion, ENN held high in application. No motor VM in this build's bench procedure. |
| PB12 | Momentary button to GND | Latches a reported flag only. |
| **PB1** | Lower endstop, dry normally closed switch | Switch NC to PB1, COM to GND. MCU pull-up to 3.3 V. LOW = closed/clear; HIGH = tripped **or wire open**. Do not feed 5 V or a powered module output into this dry-contact wiring. |
| 3V3 / GND | Logic power / common reference | Confirm HX711 DVDD/AVDD and bridge E+ to E− on the exact MH modules. Chip-compatible logic does not establish bridge datasheet excitation or accuracy. |

## Protocol v2

The application accepts two LF-terminated ASCII commands: `STATUS <id>` and `ZERO <id>`, with an integer identifier from 1 to 999999999. It does not accept protocol v1 or actuator commands. A `ZERO` ACK reports the new encoder reference ID; the client waits for a sample carrying that reference before relying on it. Zero is relative (not homing) and is cleared by reconnect/reference loss. Require good magnet status and re-zero after ambiguous gaps. Firmware's 4 rev/s plausibility check is the assumed hand-turn envelope, not approved motor speed.

With DTR active, output is JSONL: an immediate and periodically repeated hello, samples when either ADC updates or at the 100 ms heartbeat, and command ACKs. DTR loss clears queued frames and invalidates the encoder reference. Samples include optional v2 lower-endstop raw-open, 25 ms stability, and edge count (firmware 0.2.1 or later); an older firmware reports no switch reading. Samples retain independent observed-ready timestamps and indices, signed raw counts, freshness/saturation status, AS5600 status and time, and explicit transport/format fault counters. RX and TX work are bounded; complete records can span USB packets. Validity screening is not a substitute for scope verification, wiring checks or physical calibration.

Check host firmware tests with `bash firmware/blackpill_f401cc/tests/run_host_checks.sh` (g++ and Python). These exercise C++ source with generated test fixtures, not a connected instrument. Motor outputs, USB signals, actual timing, load and motion still require physical verification. For a commissioning plan see [Black Pill USB quickstart](../../docs/sop/BlackPill_USB_LoadRig.md).

See [pre-flash validation](PREFLASH_VALIDATION.md) for the exact build checksums, host stress coverage and the browser rehearsal driven by host-compiled firmware. The rehearsal requires g++ as well as Playwright.

References: [ST AN2606 §35/boot pin map](https://www.st.com/resource/en/application_note/an2606-introduction-to-system-memory-boot-mode-stmicroelectronics.pdf#page=177), [Avia HX711 Tables 2–3 and Fig. 2](https://datasheet.lcsc.com/lcsc/Avia-Semicon-Xiamen-HX711_C43656.pdf#page=3), [ams OSRAM AS5600 register map](https://www.mouser.com/datasheet/3/5912/1/AS5600_DS000365_5_00.pdf#page=19).

## Separate uncoupled motor commissioning target

The optional [bench motion target](BENCH_MOTION.md) builds a different USB protocol and is never built by the default command. It adds bounded real STEP/DIR output and shaft following-error reporting for an uncoupled motor under supervision. There is no motion change to the sensor-only images above, and the optional target is not approved for the test rig.
