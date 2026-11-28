"""Constants for the Momcozy BLE Pump integration."""
from __future__ import annotations

from homeassistant.components.bluetooth import BluetoothServiceInfoBleak

DOMAIN = "momcozy_ble_pump"

# Lute self-developed BLE pump protocol (M9 family)
SERVICE_UUID = "0000af00-0000-1000-8000-00805f9b34fb"
WRITE_UUID = "0000af01-0000-1000-8000-00805f9b34fb"
NOTIFY_UUID = "0000af02-0000-1000-8000-00805f9b34fb"
INDICATE_UUID = "0000af03-0000-1000-8000-00805f9b34fb"

CONF_ADDRESS = "address"

# Advertisement names observed for this device family (M9 "Mobile Flow" etc.)
ADVERTISED_NAMES = ("MobileFlow", "LT_PUMP")

# Command byte values (PumpCmdConstants)
CMD_DEVICE_INFO = 0xF0
CMD_ENCRYPT_INFO = 0xFD
CMD_STATUS_REQUEST = 0xB0
CMD_STATUS_NOTIFY = 0xD0
CMD_CONTROL = 0xC0
CMD_SWITCH_FULL_MILK = 0xF4
CMD_SWITCH_POSTURE = 0xF5
CMD_SWITCH_AUTO_PAUSE = 0xF7
CMD_SYSTEM_CONTROL = 0xFC

# Frame magic / auth payload
FRAME_HEAD = bytes([0xAA, 0x55])
AUTH_DATA = bytes([0xAA, 0x55, 0x11, 0x00])

# Control modes (PumpConstantsKt.DEFAULT_MODE_MODEL_*)
MODES = {
    "massage": 1,
    "lactation": 2,
    "mixing": 3,
    "custom": 4,
    "automatic": 5,
}
MODE_NAMES = {v: k for k, v in MODES.items()}

# Status byte (DevicesConstants)
STATUS_STOP = 0
STATUS_RUNNING = 1
STATUS_CHARGING = 2

STATUS_NAMES = {
    STATUS_STOP: "idle",
    STATUS_RUNNING: "running",
    STATUS_CHARGING: "charging",
}

# Error codes surfaced by the device (subset of common error levels)
ERROR_NAMES = {
    1: "low_battery",
    2: "high_temperature",
    5: "low_battery",
    6: "high_temperature",
    8: "milk_ok",
    9: "milk_full",
    12: "milk_ok",
    13: "milk_full",
    16: "abnormal_posture",
    24: "full_milk",
}

# System control payload values
SYS_SHUTDOWN = 1

DEFAULT_LEVEL = 3
MIN_LEVEL = 1
MAX_LEVEL = 9  # effective cap is read back from the device status

POLL_INTERVAL = 30  # seconds


def is_pump_discovery(info: BluetoothServiceInfoBleak) -> bool:
    """Return True if the discovery matches this pump family."""
    if SERVICE_UUID in info.service_uuids:
        return True
    name = info.name or ""
    return any(name.startswith(prefix) for prefix in ADVERTISED_NAMES)
