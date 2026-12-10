# Black Pill USB load-rig quickstart

This is the first-pass live acquisition path for the STM32F401CCU6 Black Pill. The board is powered through USB-C and connects directly to the same computer that opens the FDM Styrkeanalyse page. It does not join the network itself. The browser passes USB serial data to the page using Web Serial.

## Host and connection

- Use desktop Chrome or Edge on the computer with the Black Pill plugged in.
- Open the application from `localhost` or an HTTPS origin. Browsers block Web Serial on ordinary LAN `http://` pages.
- Select the Black Pill's USB CDC port and allow the page to use it. It reports a protocol/firmware greeting, then live samples.
- Firmware upload is separate from runtime USB serial. The default uses the STM32 ROM DFU bootloader through USB-C; hold BOOT0, tap NRST, release BOOT0, then upload. Use an ST-Link with the alternate PlatformIO environment if DFU is unavailable.

Pin assignments, firmware build commands, protocol and electrical notes are in [`firmware/blackpill_f401cc/README.md`](../../firmware/blackpill_f401cc/README.md). Check the printed wiring guide and the actual TMC2209 breakout silkscreen before soldering or applying motor power.

## Sensor calibration and live display

The page shows raw signed counts from the left and right HX711, the age of each reading, and AS5600 status. For a rough channel calibration:

1. Assemble the sensor mechanics and connect the complete rig. Remove the applied test load and capture a zero for each channel.
2. Enter a known reference mass. Place it so that it loads only the support cell being calibrated, then capture that channel's loaded reading. Repeat for the other channel.
3. Check each resulting draft sensitivity against at least one independent known load and verify that both channels respond in the expected direction. The displayed force is a provisional `kg-equivalent × 9.80665 m/s²` estimate.
4. Use **Tare both for this session** only to reset the current reading baseline. Tare does not replace or alter stored sensitivity.

Calibration profiles are saved in that browser's local storage and can be downloaded as JSON. These are one-point draft calibrations, not an approved laboratory calibration record. Keep reference masses, placement, calibration evidence and checks with the test record before treating force as research data.

The encoder's position is relative to firmware start or the last **Zero relative encoder** command. Enter the measured screw lead before using the displayed travel estimate. It is crosshead/screw travel, not specimen midspan deflection. Confirm direction while unloaded.

## Motion, files and scientific workflow

The actuator panel uses finite STEP/DIR jogs, capped in firmware to 2,000 steps, 300 steps/s and five seconds per command. **Arm driver** enables the TMC2209; **Stop pulses, keep torque** stops stepping while retaining holding torque; **Disable driver** releases it. Current remains set by the TMC2209 RP1 potentiometer. There are no limit switches in this wiring and PB12 is only a software stop. Supervise every movement.

Live capture retains up to 50,000 sample rows in the browser tab and can download both a CSV and raw newline-delimited JSON frames. The CSV preserves raw counts and timestamps and repeats the calibration IDs/reference values, active session zero, screw pitch and encoder sign used for its provisional force/travel estimates. Keep the raw JSONL and downloaded device profile alongside the CSV.

This bridge does not automatically create a scientific Flexure Run or assert that calibration is valid. Use the existing flexure workflow and its required source, geometry, calibration and acquisition evidence to prepare and review an analysis input. Do not label a live capture as an accepted material test until the data mapping and calibration have been checked.

