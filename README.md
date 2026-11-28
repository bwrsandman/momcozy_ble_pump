# Momcozy BLE Pump for Home Assistant

Local control and monitoring for Momcozy BLE breast pumps (Lute
self-developed protocol, M9 "Mobile Flow" family) - no cloud, no vendor
account, no vendor app.

## Features

- **Switch**: start / stop pumping
- **Select**: mode (massage, lactation, mixing, custom, automatic)
- **Number**: suction level (effective cap is read back from the device)
- **Sensors**: battery, state, level, side (L/R), error code, session time, firmware
- **Event entity**: notifications - start/stop, milk OK/full, charge, faults
- Works through **ESPHome Bluetooth proxies** (active mode) - no radio needed
  on the Home Assistant box; or a local Bluetooth adapter

## Install (HACS)

1. HACS -> menu (three dots)  -> Custom repositories -> add this repo, category *Integration*.
2. Install "Momcozy BLE Pump", restart Home Assistant.
3. Power the pump on (it must be advertising). Settings -> Devices & Services ->
   add **Momcozy BLE Pump** - the pump appears in the discovered list.

## Install (manual)

Copy the `custom_components/momcozy_ble_pump/` directory here into your `custom_components/`
directory and restart.

## Requirements

- Home Assistant 2024.12+
- The pump in Bluetooth range of an ESPHome **active** Bluetooth proxy
  (`bluetooth_proxy: active: true`) or a local Bluetooth adapter

## Scope

Supports the Lute self-developed BLE pump protocol (`AA 55` frames over the
`af00` GATT service). Does **not** support Tuya-based Momcozy devices
(cameras, monitors) - those are covered by the Tuya integration.

## Troubleshooting

- **Pump not discovered**: it must be powered on and advertising. The
  advertisement appears in pairing mode and (typically) shortly after
  power-on; if yours only advertises in pairing mode, enter pairing mode
  when adding the device.
- **Config fails at handshake**: bring the pump closer to the proxy and
  retry; GATT through a distant proxy is flaky below ~ -90 dBm.

## Protocol

Reconstructed from the vendor app and the pump firmware; see the project's
`PROTOCOL.md` for the full wire documentation (frame layout, command set,
per-device XOR key, status payload map).

## Development

Run the tests:

```
pip install pytest
pytest tests/
```

The protocol and metadata tests run standalone. The coordinator smoke tests
also run when the `homeassistant` package is installed; otherwise they skip.
