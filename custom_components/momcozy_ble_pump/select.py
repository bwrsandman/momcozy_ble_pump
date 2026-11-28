"""Select platform: pumping mode."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MODE_NAMES, MODES
from .coordinator import MomcozyPumpCoordinator
from .protocol import PumpStatus


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: MomcozyPumpCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([PumpModeSelect(coordinator)])


class PumpModeSelect(CoordinatorEntity[MomcozyPumpCoordinator], SelectEntity):
    """Pick the pumping mode."""

    _attr_has_entity_name = True
    _attr_name = "Mode"
    _attr_options = list(MODES.keys())
    _attr_icon = "mdi:tune-vertical"

    def __init__(self, coordinator: MomcozyPumpCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_mode"

    @property
    def current_option(self) -> str | None:
        data = self.coordinator.data or {}
        status: PumpStatus | None = data.get("status")
        if status is None:
            return None
        return MODE_NAMES.get(status.model)

    async def async_select_option(self, option: str) -> None:
        running = None
        data = self.coordinator.data or {}
        status: PumpStatus | None = data.get("status")
        running = status is not None and status.status == 1
        await self.coordinator.set_running(running, model=MODES[option])

    @property
    def device_info(self):
        return {"identifiers": {(DOMAIN, self.coordinator.address)}}
