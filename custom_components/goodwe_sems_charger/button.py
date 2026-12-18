"""Start and stop buttons."""

from __future__ import annotations

import asyncio

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import SemsError
from .entity import ChargerEntity


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    c = entry.runtime_data
    async_add_entities([ChargeButton(c, "start_charging", True), ChargeButton(c, "stop_charging", False)])


class ChargeButton(ChargerEntity, ButtonEntity):
    def __init__(self, coordinator, key: str, start: bool) -> None:
        super().__init__(coordinator, key)
        self._start = start
        self._attr_icon = "mdi:ev-station" if start else "mdi:stop-circle-outline"

    async def async_press(self) -> None:
        client, charger = self.coordinator.client, self.coordinator.charger
        try:
            if self._start:
                ok = await client.start_charge(charger)
            else:
                ok = await client.stop_charge(charger)
        except SemsError as err:
            raise HomeAssistantError(f"SEMS+ refused the command: {err}") from err
        if ok is False:
            raise HomeAssistantError("SEMS+ answered that the command did not go through")
        # SEMS+ takes a little while to show the change.
        await asyncio.sleep(10)
        await self.coordinator.async_request_refresh()
