"""Event platform: pump notifications (status changes, errors, milk alerts)."""
from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, ERROR_NAMES, STATUS_NAMES
from .coordinator import MomcozyPumpCoordinator
from .protocol import PumpStatus


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    coordinator: MomcozyPumpCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([PumpEvent(coordinator)])


class PumpEvent(CoordinatorEntity[MomcozyPumpCoordinator], EventEntity):
    """Pump notification events.

    Fires whenever the reported status or error code changes:
    start/stop, charging, milk OK/full, battery warnings, faults.
    """

    _attr_has_entity_name = True
    _attr_name = "Notifications"
    _attr_event_types = ["pump"]

    def __init__(self, coordinator: MomcozyPumpCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.address}_events"
        self._last: PumpStatus | None = None
        coordinator.async_add_listener(self._on_update)

    @callback
    def _on_update(self) -> None:
        data = self.coordinator.data or {}
        status: PumpStatus | None = data.get("status")
        if status is None:
            return
        last = self._last
        self._last = status
        if last is None:
            return  # first poll: no change to report
        changes = {}
        if status.status != last.status:
            changes["status"] = STATUS_NAMES.get(status.status, str(status.status))
        if status.level != last.level:
            changes["level"] = status.level
        if status.error_type != last.error_type:
            changes["error"] = ERROR_NAMES.get(status.error_type, str(status.error_type))
        if changes:
            self._trigger_event("pump", changes)

    @property
    def device_info(self):
        return {"identifiers": {(DOMAIN, self.coordinator.address)}}
