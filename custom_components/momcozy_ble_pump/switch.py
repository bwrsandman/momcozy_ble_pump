"""Switch platform: start/stop pumping."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, STATUS_RUNNING
from .coordinator import MomcozyPumpCoordinator
from .protocol import PumpStatus


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: MomcozyPumpCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([PumpRunSwitch(coordinator)])


class PumpRunSwitch(CoordinatorEntity[MomcozyPumpCoordinator], SwitchEntity):
    """Turn the pump on and off."""

    _attr_has_entity_name = True
    _attr_name = "Pumping"
    _attr_icon = "mdi:pump"

    def __init__(self, coordinator: MomcozyPumpCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_pumping"

    @property
    def is_on(self) -> bool | None:
        data = self.coordinator.data or {}
        status: PumpStatus | None = data.get("status")
        if status is None:
            return None
        return status.status == STATUS_RUNNING

    async def async_turn_on(self, **kwargs) -> None:
        await self.coordinator.set_running(True)

    async def async_turn_off(self, **kwargs) -> None:
        await self.coordinator.set_running(False)

    @property
    def device_info(self):
        return {"identifiers": {(DOMAIN, self.coordinator.address)}}
