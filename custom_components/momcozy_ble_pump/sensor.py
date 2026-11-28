"""Sensors for the Momcozy BLE Pump."""
from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, ERROR_NAMES, MODE_NAMES, STATUS_NAMES
from .coordinator import MomcozyPumpCoordinator
from .protocol import DeviceInfo, PumpStatus


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: MomcozyPumpCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            MomcozySensor(coordinator, "battery", "Battery", SensorDeviceClass.BATTERY, "%"),
            MomcozySensor(coordinator, "status", "State", None, None),
            MomcozySensor(coordinator, "level", "Level", None, None),
            MomcozySensor(coordinator, "direction", "Side", None, None),
            MomcozySensor(coordinator, "error", "Error", None, None),
            MomcozySensor(coordinator, "model", "Mode", None, None),
            MomcozySensor(coordinator, "total_time", "Session time", None, "min"),
            MomcozyInfoSensor(coordinator),
        ]
    )


def _get_status(coordinator: MomcozyPumpCoordinator) -> PumpStatus | None:
    data = coordinator.data or {}
    return data.get("status")


class MomcozySensor(CoordinatorEntity[MomcozyPumpCoordinator], SensorEntity):
    """A pump status sensor."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: MomcozyPumpCoordinator,
        attr: str,
        name: str,
        device_class: str | None,
        unit: str | None,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_{attr}"
        self._attr_name = name
        self._attr_device_class = device_class
        self._attr_native_unit_of_measurement = unit
        self._attr = attr

    @property
    def native_value(self) -> str | int | None:
        status = _get_status(self.coordinator)
        if status is None:
            return None
        value = getattr(status, self._attr, None)
        if value is None:
            return None
        if self._attr == "status":
            return STATUS_NAMES.get(value, f"unknown_{value}")
        if self._attr == "direction":
            return "left" if value == 0 else "right"
        if self._attr == "model":
            return MODE_NAMES.get(value, f"mode_{value}")
        if self._attr == "error":
            if value == 0:
                return "none"
            return ERROR_NAMES.get(value, f"error_{value}")
        if self._attr == "total_time":
            return int(value)
        return value

    @property
    def device_info(self):
        return {"identifiers": {(DOMAIN, self.coordinator.address)}}


class MomcozyInfoSensor(CoordinatorEntity[MomcozyPumpCoordinator], SensorEntity):
    """Firmware version sensor (from the F0 handshake)."""

    _attr_has_entity_name = True
    _attr_name = "Firmware"
    _attr_device_class = SensorDeviceClass.VERSION

    def __init__(self, coordinator: MomcozyPumpCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_firmware"

    @property
    def native_value(self) -> str | None:
        data = self.coordinator.data or {}
        info: DeviceInfo | None = data.get("info")
        if info is None:
            return None
        return f"{info.software_version}.{info.hardware_version}"

    @property
    def extra_state_attributes(self):
        data = self.coordinator.data or {}
        info: DeviceInfo | None = data.get("info")
        if info is None:
            return None
        return {
            "serial_number": info.serial,
            "product_num": info.product_num,
            "hardware_version": info.hardware_version,
        }

    @property
    def device_info(self):
        return {"identifiers": {(DOMAIN, self.coordinator.address)}}
