"""Polls SEMS+ for the charger's latest charging session."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import Charger, SemsAuthError, SemsClient, SemsError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class ChargerCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: SemsClient, charger: Charger) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=f"{DOMAIN} {charger.sn}", update_interval=SCAN_INTERVAL
        )
        self.client = client
        self.charger = charger
        self.device_info = DeviceInfo(
            identifiers={(DOMAIN, charger.sn)},
            manufacturer="GoodWe",
            model=charger.model,
            name=charger.name,
            serial_number=charger.sn,
        )

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            last = await self.client.last_charge(self.charger)
        except SemsAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except SemsError as err:
            raise UpdateFailed(str(err)) from err
        log = last.get("chargeLog") or {}
        return {"log": log, "curve": last.get("curveList") or []}
