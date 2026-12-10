# STM32F401 Black Pill load-rig firmware

This target is for the STM32F401CCU6 Black Pill shown in the project wiring guide. It uses the STM32 Arduino core through PlatformIO, native USB CDC for the computer connection, two HX711 inputs, an AS5600 encoder and STEP/DIR/EN control of the TMC2209. The firmware does not use Wi-Fi or the TMC2209 UART.

## Build and USB-C flash

Install PlatformIO Core, then from the repository root:

```sh
pio run -d firmware/blackpill_f401cc -e blackpill_f401cc
pio run -d firmware/blackpill_f401cc -e blackpill_f401cc -t upload
```

The default upload environment uses the STM32 ROM USB DFU bootloader. Use a USB-C cable with data wires. To enter DFU, hold **BOOT0**, tap **NRST**, then release **BOOT0**; start the upload while the board enumerates as an STM32 DFU device. After upload, tap **NRST** to boot the application. Normal operation then appears as a USB CDC serial port. The `115200` setting is a host convention for CDC, not the physical USB bit rate.

If the ROM DFU path or the board's USB connector is troublesome, use the included ST-Link environment:

```sh
pio run -d firmware/blackpill_f401cc -e blackpill_f401cc_stlink -t upload
```

Connect SWDIO, SWCLK and GND; connect target-voltage reference as required by the programmer. The Black Pill remains powered from USB-C. Do not connect an ST-Link 3.3 V power output in parallel with another supply unless that programmer explicitly supports it. An optional NRST connection can help recover a board that is not running application firmware.

## Wiring used by this firmware

| Black Pill pin | Connects to | Notes |
|---|---|---|
| PB8 | Left HX711 DT/DOUT | Digital data input |
| PB9 | Left HX711 SCK | Firmware clocks one 24-bit read and selects channel A, gain 128 |
| PB13 | Right HX711 DT/DOUT | Digital data input |
| PB14 | Right HX711 SCK | Same timing and gain as left channel |
| PB6 | AS5600 SCL | I2C1 clock, 100 kHz |
| PB7 | AS5600 SDA | I2C1 data |
| PB15 | TMC2209 STEP | Bounded step pulses |
| PA1 | TMC2209 DIR | Positive step command sets this high; check the real direction unloaded |
| PA6 | TMC2209 EN/ENN | Active low; firmware initializes it disabled |
| PB12 | Momentary button to GND | Debounced software stop while moving; not an emergency stop |
| 3V3, GND | Sensor/module logic supply and common ground | Keep MCU-facing logic at 3.3 V |

Power the Black Pill from its USB-C connector. Power the stepper motor from the TMC2209 VM supply, not the Black Pill 3V3 pin. Join the motor supply ground to Black Pill ground. Set the TMC2209 motor current with its board potentiometer (RP1); firmware does not configure current over UART. Check the exact breakout's pin labels before applying motor power.

The HX711 RATE strap on the individual breakout determines its conversion rate. Firmware reads whenever DOUT indicates a completed conversion; it does not change RATE. The sensor headers should be powered at 3.3 V so their data outputs are safe for the MCU.

## USB protocol v1

The device emits one JSON object per line. It repeats `hello` every two seconds so a host may open the port after the board has booted. A `sample` is emitted when either HX711 has a new conversion, and at least once every 100 ms as a heartbeat. `left_new` and `right_new` identify which readings are newly converted; the two channels can have different ages. Frames use a bounded nonblocking transmit queue so a stalled USB host cannot block sensor and motion servicing. Sequence gaps expose dropped samples if the host stops reading for long enough.

Host commands are also one JSON object per line:

| Command | Effect |
|---|---|
| `{"cmd":"status"}` | Acknowledge and report driver/motion state |
| `{"cmd":"arm"}` | Enable the TMC2209; no motion |
| `{"cmd":"disarm"}` | Stop pulses and release holding torque |
| `{"cmd":"stop"}` | Stop step pulses but keep holding torque enabled |
| `{"cmd":"zero_encoder"}` | Set relative AS5600 count to zero while stopped |
| `{"cmd":"move","steps":100,"rate_sps":100}` | Finite signed jog; firmware caps magnitude, rate and duration |

The accepted jog range is at most 2,000 steps, 5–300 steps/s and 5 seconds per command. Invalid commands receive an `ack` with `ok:false`. Samples retain signed raw HX711 counts, per-channel freshness/age, encoder status and count delta, and actuator state. HX711 values are not force units until calibrated by the host.

The AS5600 is single-turn. Firmware unwraps changes while running and reports a session-relative count; it cannot recover turns made while unpowered. Software zero is a reference point, not a homing operation. The supplied wiring has no travel limit switches or hardware emergency-stop circuit. Keep motion supervised and the travel path clear; `stop` is only a software command.

## References

- [PlatformIO BlackPill F401CC board configuration](https://docs.platformio.org/en/stable/boards/ststm32/blackpill_f401cc.html)
- [PlatformIO STM32 framework USB CDC build flags](https://docs.platformio.org/en/latest/platforms/ststm32_extra.html)
- [ST AN2606 system-memory bootloader notes for STM32F401xB(C)](https://www.st.com/resource/en/application_note/an2606-introduction-to-system-memory-boot-mode-stmicroelectronics.pdf)

