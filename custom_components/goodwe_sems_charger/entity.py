"""Shared base for the charger's entities."""

from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .coordinator import ChargerCoordinator


class ChargerEntity(CoordinatorEntity[ChargerCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: ChargerCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.charger.sn}_{key}"
        self._attr_device_info = coordinator.device_info
