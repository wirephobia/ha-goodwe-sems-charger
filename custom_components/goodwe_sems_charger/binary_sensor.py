"""Charging on/off, from the session's live power."""

from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import ChargerEntity

RAW_FIELDS = ("status", "overViewStatus", "workStu", "charGun", "maxCharP", "chargePileSN")


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([ChargingSensor(entry.runtime_data, "charging")])


class ChargingSensor(ChargerEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.BATTERY_CHARGING

    @property
    def _log(self) -> dict:
        return (self.coordinator.data or {}).get("log", {})

    @property
    def is_on(self) -> bool | None:
        power = self._log.get("pevChar")
        try:
            return float(power) > 0.1
        except (TypeError, ValueError):
            return None

    @property
    def extra_state_attributes(self) -> dict:
        # The meaning of SEMS+'s status numbers isn't known yet; kept for learning.
        return {f"sems_{k}": self._log.get(k) for k in RAW_FIELDS if k != "chargePileSN"}
