"""Calendar entity: the meetings of the organisation."""

from __future__ import annotations

from datetime import datetime, timedelta

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from .coordinator import RaadsradarConfigEntry, RaadsradarCoordinator
from .entity import RaadsradarEntity
from .model import Meeting

PARALLEL_UPDATES = 0
# Meetings carry only a start time; show them as a block of this length.
DEFAULT_DURATION = timedelta(hours=2)


def to_event(meeting: Meeting) -> CalendarEvent:
    """Turn a meeting into a calendar event."""
    lines = [*meeting.agenda, "", meeting.url] if meeting.agenda else [meeting.url]
    return CalendarEvent(
        start=meeting.start,
        end=meeting.start + DEFAULT_DURATION,
        summary=meeting.kind,
        description="\n".join(lines),
        uid=meeting.entity_id,
    )


class MeetingCalendar(RaadsradarEntity, CalendarEntity):
    """Meetings from PAST_DAYS ago up to the look-ahead window."""

    def __init__(self, coordinator: RaadsradarCoordinator) -> None:
        """Initialise the calendar."""
        super().__init__(coordinator, "meetings")

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next meeting."""
        now = dt_util.utcnow()
        for meeting in self.coordinator.data.meetings:
            if meeting.start + DEFAULT_DURATION > now:
                return to_event(meeting)
        return None

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        """Return the meetings that overlap the requested window."""
        return [
            to_event(m)
            for m in self.coordinator.data.meetings
            if m.start < end_date and m.start + DEFAULT_DURATION > start_date
        ]


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RaadsradarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the calendar."""
    async_add_entities([MeetingCalendar(entry.runtime_data)])
