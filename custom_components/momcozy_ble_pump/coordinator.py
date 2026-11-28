"""Coordinator for the Momcozy BLE Pump integration.

Maintains the BLE connection through Home Assistant's Bluetooth framework
(which routes through ESPHome Bluetooth proxies automatically), performs the
F0/FD handshake, polls status and consumes notify pushes.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    AUTH_DATA,
    CMD_CONTROL,
    CMD_DEVICE_INFO,
    CMD_ENCRYPT_INFO,
    CMD_STATUS_NOTIFY,
    CMD_STATUS_REQUEST,
    CMD_SYSTEM_CONTROL,
    DOMAIN,
    POLL_INTERVAL,
    SYS_SHUTDOWN,
)
from .protocol import (
    DeviceInfo,
    PumpStatus,
    build_control_payload,
    build_frame,
    parse_frame,
)

_LOGGER = logging.getLogger(__name__)

CONNECT_TIMEOUT = 20
OP_TIMEOUT = 10


class MomcozyPumpCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator for one pump."""

    def __init__(
        self,
        hass: HomeAssistant,
        address: str,
        entry_title: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {address}",
            update_interval=timedelta(seconds=POLL_INTERVAL),
        )
        self.address = address
        self.entry_title = entry_title
        self._client: BleakClientWithServiceCache | None = None
        self._key = 0
        self.device_info: DeviceInfo | None = None

    # ------------------------------------------------------------ connection
    def _get_ble_device(self):
        return bluetooth.async_ble_device_from_address(
            self.hass, self.address, connectable=True
        )

    @callback
    def _on_disconnect(self, _client) -> None:
        _LOGGER.debug("%s: disconnected", self.address)
        self._client = None
        self._key = 0
        # let the next poll reconnect

    @callback
    def _on_notify(self, _char, data: bytearray) -> None:
        self._handle_frame(bytes(data))

    def _handle_frame(self, data: bytes) -> None:
        frame = parse_frame(data, self._key)
        if frame is None:
            # device may respond to F0 plaintext even after key is set
            frame = parse_frame(data, 0)
            if frame is None:
                _LOGGER.debug("%s: unparsed frame: %s", self.address, data.hex())
                return
        cmd_type, cmd, payload = frame
        _LOGGER.debug("%s: cmd=%02x type=%02x len=%d", self.address, cmd, cmd_type, len(payload))
        if cmd == CMD_DEVICE_INFO and not self.device_info:
            self.device_info = DeviceInfo.parse(payload)
            _LOGGER.info(
                "%s: device info: product=%d sw=%d hw=%d serial=%s",
                self.address,
                self.device_info.product_num,
                self.device_info.software_version,
                self.device_info.hardware_version,
                self.device_info.serial,
            )
        elif cmd in (CMD_STATUS_REQUEST, CMD_STATUS_NOTIFY):
            status = PumpStatus.parse(payload)
            self.async_set_updated_data({**(self.data or {}), "status": status})
        elif cmd == CMD_ENCRYPT_INFO:
            _LOGGER.debug("%s: encryption ack: %s", self.address, payload.hex())

    async def _ensure_connected(self) -> BleakClientWithServiceCache:
        """Connect if needed and perform the F0/FD handshake."""
        if self._client is not None and self._client.is_connected:
            return self._client
        ble_device = self._get_ble_device()
        if ble_device is None:
            raise UpdateFailed(f"No Bluetooth device found for {self.address}")
        client = await establish_connection(
            BleakClientWithServiceCache,
            ble_device,
            self.address,
            disconnected_callback=self._on_disconnect,
            max_attempts=2,
        )
        self._client = client
        await client.start_notify(
            "0000af02-0000-1000-8000-00805f9b34fb", self._on_notify
        )
        await self._handshake()
        return client

    async def _handshake(self) -> None:
        """F0 device info (plaintext) then FD key echo (plaintext)."""
        client = self._client
        assert client is not None
        self._key = 0
        self.device_info = None
        await client.write_gatt_char(
            "0000af01-0000-1000-8000-00805f9b34fb",
            build_frame(0x00, CMD_DEVICE_INFO, AUTH_DATA, key=0),
            response=False,
        )
        for _ in range(10):  # wait for the notify callback to store info
            await asyncio.sleep(0.3)
            if self.device_info:
                break
        if not self.device_info:
            raise UpdateFailed("Pump did not answer the device-info handshake")
        self._key = self.device_info.encrypt_key
        # echo the key back to enable the encrypted session (plaintext frame)
        await client.write_gatt_char(
            "0000af01-0000-1000-8000-00805f9b34fb",
            build_frame(0x00, CMD_ENCRYPT_INFO, bytes([self._key]), key=0),
            response=False,
        )
        await asyncio.sleep(0.3)

    # ------------------------------------------------------------ operations
    async def _send(self, cmd: int, payload: bytes) -> None:
        client = await self._ensure_connected()
        await client.write_gatt_char(
            "0000af01-0000-1000-8000-00805f9b34fb",
            build_frame(0x00, cmd, payload, key=self._key),
            response=False,
        )

    async def request_status(self) -> None:
        await self._send(CMD_STATUS_REQUEST, b"")

    async def set_running(
        self, running: bool, model: int | None = None, level: int | None = None
    ) -> None:
        """Start/stop pumping. Model/level default to the last reported ones."""
        data = self.data or {}
        status: PumpStatus | None = data.get("status")
        cur_model = status.model if status else 1
        cur_level = status.level if status else 1
        await self._send(
            CMD_CONTROL,
            build_control_payload(
                running,
                model or cur_model or 1,
                level or cur_level or 1,
            ),
        )
        await asyncio.sleep(1)
        await self.request_status()

    async def shutdown(self) -> None:
        await self._send(CMD_SYSTEM_CONTROL, bytes([SYS_SHUTDOWN]))

    async def set_switch(self, cmd: int, on: bool) -> None:
        await self._send(cmd, bytes([1 if on else 0]))

    # ------------------------------------------------------------ polling
    async def _async_update_data(self) -> dict[str, Any]:
        try:
            await self._ensure_connected()
            data = dict(self.data or {})
            if self.device_info:
                data["info"] = self.device_info
            # notify callbacks refresh the status between polls; ask once
            # per poll in case the pump pushed nothing
            await self._send(CMD_STATUS_REQUEST, b"")
            await asyncio.sleep(1)
            status = (self.data or {}).get("status")
            if status is not None:
                data["status"] = status
            return data
        except TimeoutError as err:
            raise UpdateFailed(f"Timeout talking to pump: {err}") from err
        except Exception as err:  # noqa: BLE001
            raise UpdateFailed(f"Unexpected error: {err}") from err

    async def async_shutdown(self) -> None:
        """Close the connection on unload."""
        client = self._client
        self._client = None
        try:
            if client is not None:
                await client.disconnect()
        finally:
            await super().async_shutdown()
