"""Momcozy BLE Pump integration.

Local control and monitoring for Momcozy BLE breast pumps (Lute
self-developed protocol, M9 family) via Home Assistant's Bluetooth
framework, including ESPHome Bluetooth proxies.
"""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .coordinator import MomcozyPumpCoordinator

PLATFORMS: list[str] = ["sensor", "switch", "select", "number", "event"]

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up the pump from a config entry."""
    coordinator = MomcozyPumpCoordinator(hass, entry.data["address"], entry.title)
    # Fetch before platforms subscribe so they receive initialized data.
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator: MomcozyPumpCoordinator = hass.data[DOMAIN].pop(entry.entry_id)
        await coordinator.async_shutdown()
    return unload_ok
