"""Base entity for Council Radar NL."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import RaadsradarCoordinator
from .model import search_url


class RaadsradarEntity(CoordinatorEntity[RaadsradarCoordinator]):
    """An entity of the organisation device."""

    _attr_has_entity_name = True
    _attr_attribution = "Data: OpenBesluitvorming (CC0), from the public body's own council information system"

    def __init__(self, coordinator: RaadsradarCoordinator, key: str) -> None:
        """Initialise the entity."""
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self._attr_translation_key = key
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.unique_id or entry.entry_id)},
            entry_type=DeviceEntryType.SERVICE,
            name=entry.title,
            manufacturer="OpenBesluitvorming",
            model="Raadsinformatie",
            configuration_url=search_url(coordinator.organization),
        )
