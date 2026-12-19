"""Event entity: new keyword matches and newly published meetings."""

from __future__ import annotations

from homeassistant.components.event import EventEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import EVENT_TYPES
from .coordinator import RaadsradarConfigEntry, RaadsradarCoordinator
from .entity import RaadsradarEntity

PARALLEL_UPDATES = 0


class NewItemEvent(RaadsradarEntity, EventEntity):
    """Fires once per new match or newly published meeting."""

    def __init__(self, coordinator: RaadsradarCoordinator) -> None:
        """Initialise the event entity."""
        super().__init__(coordinator, "new_item")
        self._attr_event_types = list(EVENT_TYPES)
        # -1: events of the poll before the entity existed fire once it is added.
        self._poll = -1

    async def async_added_to_hass(self) -> None:
        """Fire what the first poll found, then follow updates."""
        await super().async_added_to_hass()
        self.hass.loop.call_soon(self._handle_coordinator_update)

    @callback
    def _handle_coordinator_update(self) -> None:
        data = self.coordinator.data
        if data.poll == self._poll:
            return
        self._poll = data.poll
        for event_type, attrs in data.events:
            self._trigger_event(event_type, attrs)
            self.async_write_ha_state()


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RaadsradarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the event entity."""
    async_add_entities([NewItemEvent(entry.runtime_data)])
