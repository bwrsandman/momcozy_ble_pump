"""Number platform: suction level."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEFAULT_LEVEL, DOMAIN, MAX_LEVEL, MIN_LEVEL
from .coordinator import MomcozyPumpCoordinator
from .protocol import PumpStatus


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: MomcozyPumpCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([PumpLevelNumber(coordinator)])


class PumpLevelNumber(CoordinatorEntity[MomcozyPumpCoordinator], NumberEntity):
    """Suction level.

    The effective maximum is whatever the device clamps to; the applied
    value is read back from the status response and reflected here.
    """

    _attr_has_entity_name = True
    _attr_name = "Level"
    _attr_native_min = MIN_LEVEL
    _attr_native_max = MAX_LEVEL
    _attr_native_step = 1
    _attr_icon = "mdi:numeric"

    def __init__(self, coordinator: MomcozyPumpCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_level"

    @property
    def native_value(self) -> float | None:
        data = self.coordinator.data or {}
        status: PumpStatus | None = data.get("status")
        if status is None or status.level == 0:
            return None
        return float(status.level)

    async def async_set_native_value(self, value: float) -> None:
        data = self.coordinator.data or {}
        status: PumpStatus | None = data.get("status")
        running = status is not None and status.status == 1
        level = int(value)
        await self.coordinator.set_running(running, level=level)
        # if the device clamped, the next status poll reports the real value

    @property
    def device_info(self):
        return {"identifiers": {(DOMAIN, self.coordinator.address)}}
