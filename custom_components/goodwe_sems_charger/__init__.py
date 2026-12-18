"""GoodWe SEMS+ EV Charger: start/stop and readings through the SEMS+ cloud."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME, Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import Charger, SemsClient
from .const import CONF_MODEL, CONF_NAME, CONF_PLANT_ID, CONF_SN
from .coordinator import ChargerCoordinator

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SENSOR]

type ChargerConfigEntry = ConfigEntry[ChargerCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: ChargerConfigEntry) -> bool:
    client = SemsClient(
        async_get_clientsession(hass), entry.data[CONF_USERNAME], entry.data[CONF_PASSWORD]
    )
    charger = Charger(
        sn=entry.data[CONF_SN],
        plant_id=entry.data[CONF_PLANT_ID],
        model=entry.data[CONF_MODEL],
        name=entry.data[CONF_NAME],
        plant_name="",
    )
    coordinator = ChargerCoordinator(hass, entry, client, charger)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ChargerConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
