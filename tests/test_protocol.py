"""Tests for the wire protocol codec."""
import importlib.util
import sys
from pathlib import Path

import pytest

# protocol.py has no homeassistant imports, so load it straight from the
# file and skip the package __init__ (which needs homeassistant installed)
_PROTOCOL = Path(__file__).parent.parent / "custom_components" / "momcozy_ble_pump" / "protocol.py"
_spec = importlib.util.spec_from_file_location("momcozy_protocol", _PROTOCOL)
protocol = importlib.util.module_from_spec(_spec)
sys.modules["momcozy_protocol"] = protocol
_spec.loader.exec_module(protocol)

DeviceInfo = protocol.DeviceInfo
PumpStatus = protocol.PumpStatus
build_control_payload = protocol.build_control_payload
build_frame = protocol.build_frame
parse_frame = protocol.parse_frame


def test_build_device_info_request():
    # captured from a live pump: the F0 request with the auth magic
    frame = build_frame(0x00, 0xF0, bytes([0xAA, 0x55, 0x11, 0x00]), key=0)
    assert frame == bytes.fromhex("aa5500f004aa551100fc")


def test_checksum_is_complement_of_plaintext_sum():
    header = bytes([0xAA, 0x55, 0x00, 0xC0, 5])
    payload = bytes([1, 2, 3, 4, 5])
    frame = build_frame(0x00, 0xC0, payload, key=0x9D)
    assert frame[-1] == (~sum(header + payload)) & 0xFF


def test_checksum_makes_plaintext_frame_sum_to_255():
    frame = build_frame(0x00, 0xC0, bytes([1, 2, 3, 4, 5]), key=0)
    assert sum(frame) & 0xFF == 0xFF


def test_roundtrip_plaintext():
    frame = build_frame(0x01, 0xB0, b"hello", key=0)
    assert parse_frame(frame, key=0) == (0x01, 0xB0, b"hello")


def test_roundtrip_xor_key():
    payload = bytes(range(32))
    frame = build_frame(0x00, 0xC0, payload, key=0x9D)
    # on the wire the payload is actually xored
    assert frame[5:5 + len(payload)] == bytes(b ^ 0x9D for b in payload)
    assert parse_frame(frame, key=0x9D) == (0x00, 0xC0, payload)


def test_checksum_is_over_plaintext_not_wire():
    # a nonzero key changes the wire payload but must not change the checksum
    plain = build_frame(0x00, 0xD0, b"abc", key=0)
    keyed = build_frame(0x00, 0xD0, b"abc", key=0x37)
    assert plain[-1] == keyed[-1]


def test_parse_rejects_garbage():
    assert parse_frame(b"") is None
    assert parse_frame(b"\x00") is None
    assert parse_frame(b"\xaa\x55\x00") is None


def test_parse_rejects_bad_head():
    assert parse_frame(bytes.fromhex("ab5500f004aa551100fc")) is None


def test_parse_rejects_truncated_payload():
    frame = build_frame(0x00, 0xC0, bytes(10), key=0)
    assert parse_frame(frame[:8], key=0) is None


def test_parse_rejects_bad_checksum():
    frame = bytearray(build_frame(0x00, 0xC0, b"xy", key=0))
    frame[-1] ^= 0x01
    assert parse_frame(bytes(frame), key=0) is None


def test_parse_with_wrong_key_fails_checksum():
    frame = build_frame(0x00, 0xC0, b"payload", key=0x42)
    assert parse_frame(frame, key=0x00) is None


def test_empty_payload_roundtrip():
    frame = build_frame(0x00, 0xB0, b"", key=0x42)
    assert parse_frame(frame, key=0x42) == (0x00, 0xB0, b"")


def f0_payload(serial: bytes, key: int) -> bytes:
    """A synthetic device-info response in the real layout (47 bytes).

    Byte 8 is undocumented in the app parser; the real device sends 0x0B
    there and the parser skips it.
    """
    assert len(serial) == 33
    return (
        bytes([0x01, 0x01, 0x14, 0x2E])  # product, hw platform, hw ver, sw ver
        + bytes(4)  # custom id
        + bytes([0x0B])  # undocumented (byte 8)
        + bytes([0x00])  # switch byte (byte 9)
        + serial
        + bytes([0x00, key, 0x00, 0x00])  # encrypt status, key, trailing bytes
    )


def test_parse_device_info():
    serial = b"TEST-SN-1234567890".ljust(33, b"\x00")
    info = DeviceInfo.parse(f0_payload(serial, key=0x9D))
    assert info.product_num == 1
    assert info.hardware_platform == 1
    assert info.hardware_version == 20
    assert info.software_version == 46
    assert info.serial == "TEST-SN-1234567890"
    assert info.encrypt_key == 0x9D


def test_parse_device_info_short_payload_no_crash():
    info = DeviceInfo.parse(b"\x01\x02\x03")
    assert info.product_num == 0
    assert info.serial == ""


def status_payload() -> bytes:
    """A synthetic status response in the real layout (18 bytes)."""
    return (
        bytes([0x4E, 0x01, 0x00, 0x02, 0x03, 0x01, 0x01, 0x02])  # battery .. freq
        + bytes([0xE8, 0x03])  # total time = 1000
        + bytes([0x2C, 0x01])  # model time = 300
        + bytes([0x00, 0x00])  # store, error
        + bytes([0x00, 0x00])  # model total time = 0
        + bytes([0x00, 0x00])  # reserves
    )


def test_parse_status():
    status = PumpStatus.parse(status_payload())
    assert status.battery == 78
    assert status.status == 1
    assert status.direction == 0
    assert status.model == 2
    assert status.level == 3
    assert status.frequency == 2
    assert status.total_time == 1000
    assert status.model_time == 300
    assert status.error_type == 0


def test_parse_status_short_payload_no_crash():
    status = PumpStatus.parse(bytes(4))
    assert status.battery == 0
    assert status.extra == bytes(4)


def test_control_payload_defaults():
    payload = build_control_payload(True, model=2, level=3)
    assert payload == bytes([1, 2, 3, 1, 1, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF])


def test_control_payload_stop():
    payload = build_control_payload(False, model=1, level=1)
    assert payload[0] == 0


def test_control_payload_level_zero_is_clamped():
    payload = build_control_payload(True, model=1, level=0)
    assert payload[2] == 1
