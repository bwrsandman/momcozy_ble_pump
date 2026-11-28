"""Lute self-developed BLE pump wire protocol.

Frame layout:

    AA 55 <cmdType> <cmd> <len> <payload...> <csum>
    csum = (~sum(AA 55 cmdType cmd len PLAINTEXT payload)) & 0xFF
    payload on the wire = plaintext XOR encryptKey (key 0 for the F0/FD handshake)
"""
from __future__ import annotations

from dataclasses import dataclass, field


def build_frame(cmd_type: int, cmd: int, payload: bytes, key: int = 0) -> bytes:
    """Encode a frame. The checksum is over the plaintext payload."""
    csum = (~sum(bytes([0xAA, 0x55, cmd_type, cmd, len(payload)]) + payload)) & 0xFF
    wire = bytes(b ^ key for b in payload)
    return bytes([0xAA, 0x55, cmd_type, cmd, len(payload)]) + wire + bytes([csum])


def parse_frame(data: bytes, key: int = 0) -> tuple[int, int, bytes] | None:
    """Decode a received frame. Returns (cmd_type, cmd, plaintext payload)."""
    if len(data) < 6 or data[0] != 0xAA or data[1] != 0x55:
        return None
    n = data[4]
    if len(data) < 6 + n:
        return None
    payload = bytes(b ^ key for b in data[5 : 5 + n])
    expect = (~sum(data[:5] + payload)) & 0xFF
    if data[5 + n] != expect:
        return None
    return data[2], data[3], payload


@dataclass
class DeviceInfo:
    """Parsed F0 device-info payload."""

    product_num: int = 0
    hardware_platform: int = 0
    hardware_version: int = 0
    software_version: int = 0
    custom_id: int = 0
    switch_byte: int = 0
    serial: str = ""
    encrypt_status: int = 0
    encrypt_key: int = 0

    @classmethod
    def parse(cls, payload: bytes) -> DeviceInfo:
        if len(payload) < 45:
            return cls()
        return cls(
            product_num=payload[0] & 0xFF,
            hardware_platform=payload[1] & 0xFF,
            hardware_version=payload[2] & 0xFF,
            software_version=payload[3] & 0xFF,
            custom_id=int.from_bytes(payload[4:8], "little"),
            switch_byte=payload[9] & 0xFF,
            serial=payload[10:43].decode("utf-8", "replace").rstrip("\x00"),
            encrypt_status=payload[43] & 0xFF,
            encrypt_key=payload[44] & 0xFF,
        )


@dataclass
class PumpStatus:
    """Parsed B0/D0 status payload (18 bytes)."""

    battery: int = 0
    status: int = 0
    direction: int = 0
    model: int = 0
    level: int = 0
    custom_model: int = 0
    custom_level: int = 0
    frequency: int = 0
    total_time: int = 0
    model_time: int = 0
    store: int = 0
    error_type: int = 0
    model_total_time: int = 0
    extra: bytes = field(default_factory=bytes)

    @classmethod
    def parse(cls, payload: bytes) -> PumpStatus:
        if len(payload) < 18:
            return cls(extra=payload)
        return cls(
            battery=payload[0] & 0xFF,
            status=payload[1] & 0xFF,
            direction=payload[2] & 0xFF,
            model=payload[3] & 0xFF,
            level=payload[4] & 0xFF,
            custom_model=payload[5] & 0xFF,
            custom_level=payload[6] & 0xFF,
            frequency=payload[7] & 0xFF,
            total_time=int.from_bytes(payload[8:10], "little"),
            model_time=int.from_bytes(payload[10:12], "little"),
            store=payload[12] & 0xFF,
            error_type=payload[13] & 0xFF,
            model_total_time=int.from_bytes(payload[14:16], "little"),
            extra=payload[16:],
        )


def build_control_payload(
    running: bool,
    model: int,
    level: int,
    custom_model: int = 1,
    custom_level: int = 1,
    frequency: int = 0xFF,
) -> bytes:
    """C0 control payload: [status, mode, level, customModel, customLevel, freq, FF*4]."""
    return bytes(
        [
            1 if running else 0,
            model & 0xFF,
            max(1, level) & 0xFF,
            custom_model & 0xFF,
            custom_level & 0xFF,
            frequency & 0xFF,
            0xFF,
            0xFF,
            0xFF,
            0xFF,
        ]
    )
