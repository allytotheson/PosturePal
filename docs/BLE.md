# nRF52840 BLE integration

The nRF owns sensing, VQF, calibration, thresholds, persistence, alerts and fault
handling. The [native desktop app](../desktop/README.md) connects, sends commands,
and displays readings. No cloud service or account is needed.

BLE is automatically compiled for **Adafruit Feather nRF52840 Express**, using
Adafruit nRF52 core 1.7.0 and its bundled Bluefruit library. The M4 build remains
USB-only; its hardware does not include a BLE radio. Build/upload with:

```sh
python3 tools/build.py --board nrf52840
python3 tools/build.py --board nrf52840 --upload --port YOUR_PORT
```

## Desktop interface

Run the app in [desktop/posturepal](../desktop/README.md) using the desktop setup
instructions. Select **BLE vest**, scan, select PosturePal and connect. Verify
physical axes before sending `axes` and `mount-ok`; see [setup](SETUP.md).
Calibration and motor commands behave the same over BLE and USB.
The former browser demo has been removed.

## GATT contract, protocol version 1

Advertised name: `PosturePal`. Filter by service UUID, not the name. One central
connection is supported. Advertising resumes after disconnect.

| Item | UUID | Operation |
| --- | --- | --- |
| Nordic UART service | `6e400001-b5a3-f393-e0a9-e50e24dcca9e` | Discover |
| RX, client to device | `6e400002-b5a3-f393-e0a9-e50e24dcca9e` | Write with response |
| TX, device to client | `6e400003-b5a3-f393-e0a9-e50e24dcca9e` | Subscribe to notifications |

Commands are printable ASCII, at most 159 characters plus newline. Write in chunks
of **20 bytes maximum**, sequentially with response; terminate with LF. CR is
ignored. Invalid characters/oversized lines are discarded as invalid commands.
Do not interleave commands or send concurrent writes. Firmware has a single
completed-command mailbox; additional commands arriving before it is consumed
are dropped. The supplied client serializes writes and waits 100 ms between
commands. A GATT write response means transport receipt, **not** successful command
execution: inspect `ERR`, `ACK`, `EVENT` and `STATUS` output, and read status to
confirm settings. Do not blindly retry state-changing commands.

TX is also ASCII newline-delimited. Notifications are chunks, **not lines**;
buffer until LF. Each line is at most 639 bytes including LF. While calibrated
and active, readings arrive once per second:

```text
upper_deg=8.20 lower_deg=1.50 buzz=1 base_deg=-12.00
```

Angles are signed regional deviations from neutral, in degrees. `buzz` is the
requested alert flag, not proof of vibration (including in sensor-only mode).
`EVENT state=...` reports state transitions; `status` returns detailed state,
fault, mounting, settings and `PROTOCOL version=1 transport=newline-ascii`.
The other diagnostic text is intended for people; preserve unknown lines in logs.

USB and BLE have separate input buffers and independent output queues. BLE output
is bounded to 4096 bytes, USB to 2048 bytes; full queues drop complete new lines.
BLE sends at most one 20-byte notification per loop using the nonblocking
SoftDevice API, retrying when buffers are full. There is no lossless recording,
command transaction ID, or replay. Disconnect clears BLE partial commands and
queued output; reconnect, subscribe and request status. Local monitoring continues
when BLE or USB disconnects. Disconnect is not a pause command.

## nRF filter precision and timing checks

The pinned nRF52840 build enables `VQF_SINGLE_PRECISION` for the sketch and
vendored filter together. `status` should report `vqf_bits=32`. This avoids the
filter's default 64-bit arithmetic on the Cortex-M4F and preserves all existing
sample-gap, range, stale-data and motor fault guards. The Butterworth filter
states remain double precision as required by upstream VQF.

Use `python3 tools/build.py --board nrf52840` for the supported build. After an
upload, verify `vqf_bits`, sampling gaps and steady-state loop/filter timing under
BLE traffic and movement; host tests cannot establish the board's timing margin.
The desktop app is in [desktop/](../desktop/README.md).

## Prototype limits and verification

This is an **open, unbonded prototype service**: a nearby central can read telemetry
and send commands. OS Bluetooth permission is not device authentication. Authenticated
pairing/physical authorization needs a separate product decision before deployment
outside controlled bench testing. No OTA update or battery-level service is claimed.

Verified in development: both pinned target builds; existing sanitizer-backed core
and firmware tests; BLE fragment/overflow/mailbox/congestion/disconnect tests.
Desktop protocol and transport tests use a mocked radio. Real hardware timing,
pairing and motor behavior require bench verification.

Before considering hardware integration complete:

1. Flash nRF52840; confirm advertising, connect and read status with USB unplugged.
2. Verify axes and calibration; compare BLE values with USB and fixture movement.
3. Check pause, resume, settings validation and fault behavior through the desktop app.
4. Disconnect mid-command; reconnect and confirm no partial command executes.
5. Leave the desktop app idle/congested, reconnect, and confirm sampling timing via
   `status` remains within limits. Check `max_loop_us`/sample gaps under radio load.
6. Verify physical alert/stop behavior and continued monitoring after disconnect.

Firmware host tests exercise both VQF precision paths and the nRF sketch with BLE
compiled in. `tools/test.sh` defaults to AddressSanitizer plus
UndefinedBehaviorSanitizer. If AddressSanitizer cannot initialize on the host,
`POSTUREPAL_SANITIZERS=undefined sh tools/test.sh` runs the same checks with UBSan;
record that validation limitation rather than claiming ASan coverage.

`base_deg` is the signed L5 sagittal tilt change from neutral, sent with the
regional readings so the model can show whole-trunk lean. The desktop accepts
older lines without this suffix and labels that display as regional-only.
Update strict external parsers to accept the suffix before upgrading firmware.

## Battery telemetry

The nRF52840 Feather reports `BATTERY voltage=3.800` on status requests and
every ten seconds, including while paused. It uses PIN_VBAT/A6, the onboard
2:1 divider, an explicit 3.6 V ADC range and 12-bit resolution. See
https://learn.adafruit.com/introducing-the-adafruit-nrf52840-feather/power-management
The app shows voltage and an approximate single-cell LiPo percentage, and stores
the estimate with posture samples. Charging/load affect estimates; battery presence
and charging status cannot be determined from this measurement. USB-only operation
may produce a plausible voltage even without a battery. Values outside 2.5–4.35 V
are rejected. Older firmware remains supported with battery unreported.
M4 telemetry is unchanged. Bench-check against a multimeter before relying on it.
