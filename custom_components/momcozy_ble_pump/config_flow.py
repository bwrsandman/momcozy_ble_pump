"""Config flow for Momcozy BLE Pump."""
from __future__ import annotations

from typing import Any

from homeassistant.components.bluetooth import (
    BluetoothScanningMode,
    BluetoothServiceInfoBleak,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow
from homeassistant.data_entry_flow import FlowResult
import voluptuous as vol

from .const import CONF_ADDRESS, DOMAIN, is_pump_discovery


class MomcozyPumpConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the config flow for a pump."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered: dict[str, BluetoothServiceInfoBleak] = {}

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> FlowResult:
        """Handle a discovered pump."""
        if not is_pump_discovery(discovery_info):
            return self.async_abort(reason="not_supported")
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        self._discovered[discovery_info.address] = discovery_info
        return await self.async_step_user()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Pick a discovered pump, or enter an address manually."""
        if user_input is not None:
            address = user_input[CONF_ADDRESS]
            if address in self._discovered:
                info = self._discovered[address]
                name = info.name
            else:
                name = address
            await self.async_set_unique_id(address, raise_on_progress=False)
            self._abort_if_unique_id_configured()
            return self.async_create_entry(title=name, data={CONF_ADDRESS: address})

        # collect current discoveries that match this family
        for info in async_discovered_service_info(self.hass, False):
            if is_pump_discovery(info) and info.address not in self._discovered:
                self._discovered[info.address] = info

        addresses = {
            address: f"{info.name} ({address})" for address, info in self._discovered.items()
        }
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_ADDRESS): vol.In(addresses)
                    if addresses
                    else str
                }
            ),
            description_placeholders={
                "discovered": str(len(addresses)),
            },
        )
