"""Smoke tests for the pieces that need Home Assistant installed.

Skipped entirely when the homeassistant package is not importable, so the
protocol and metadata tests still run standalone.
"""
import pytest

ha = pytest.importorskip("homeassistant", reason="homeassistant not installed")

from custom_components.momcozy_ble_pump.coordinator import MomcozyPumpCoordinator
from custom_components.momcozy_ble_pump.protocol import build_frame

from .test_protocol import f0_payload, status_payload


def make_coordinator():
    """A coordinator instance that skips the DataUpdateCoordinator init."""
    coord = object.__new__(MomcozyPumpCoordinator)
    coord.address = "AA:BB:CC:DD:EE:FF"
    coord.data = {}
    coord.device_info = None
    coord._key = 0x9D
    return coord


def test_handle_device_info_frame():
    coord = make_coordinator()
    coord._handle_frame(build_frame(0x01, 0xF0, f0_payload(b"X" * 33, 0x9D), key=0x9D))
    assert coord.device_info is not None
    assert coord.device_info.software_version == 46


def test_handle_status_frame_updates_data():
    coord = make_coordinator()
    captured = []
    coord.async_set_updated_data = captured.append
    coord._handle_frame(build_frame(0x01, 0xD0, status_payload(), key=0x9D))
    assert len(captured) == 1
    assert captured[0]["status"].battery == 78


def test_handle_unparseable_frame_does_not_raise():
    coord = make_coordinator()
    coord._handle_frame(b"\xde\xad\xbe\xef")
    coord._handle_frame(b"\xaa\x55\x01\xf0\x40\x00")  # truncated
    coord._handle_frame(build_frame(0x99, 0x99, b"??", key=0x11))  # unknown cmd
    assert coord.data == {}


def test_handle_frame_with_stale_key_falls_back_to_plaintext():
    # the device answers F0 in plaintext even after the key is set
    coord = make_coordinator()
    coord._handle_frame(build_frame(0x01, 0xF0, f0_payload(b"Y" * 33, 0x9D), key=0))
    assert coord.device_info is not None
