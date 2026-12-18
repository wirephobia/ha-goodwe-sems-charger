"""Readings from the latest charging session."""

from __future__ import annotations

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import UnitOfEnergy, UnitOfPower, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import ChargerEntity

SENSORS = {
    # key: (field in chargeLog, unit, device class, state class)
    "charging_power": ("pevChar", UnitOfPower.KILO_WATT, SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT),
    "session_energy": ("currentChargeQuantity", UnitOfEnergy.KILO_WATT_HOUR, SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING),
    "session_duration": ("chargeTimeLength", UnitOfTime.MINUTES, SensorDeviceClass.DURATION, SensorStateClass.MEASUREMENT),
}


async def async_setup_entry(hass: HomeAssistant, entry, async_add_entities: AddEntitiesCallback) -> None:
    c = entry.runtime_data
    async_add_entities(ChargeSensor(c, key) for key in SENSORS)


class ChargeSensor(ChargerEntity, SensorEntity):
    def __init__(self, coordinator, key: str) -> None:
        super().__init__(coordinator, key)
        field, unit, dclass, sclass = SENSORS[key]
        self._field = field
        self._attr_native_unit_of_measurement = unit
        self._attr_device_class = dclass
        self._attr_state_class = sclass

    @property
    def native_value(self):
        value = (self.coordinator.data or {}).get("log", {}).get(self._field)
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None
