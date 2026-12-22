"""Sensors: next meeting, recent documents, keyword matches, source status."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import MAX_LIST_ATTR, SOURCE_STATES
from .coordinator import RaadsradarConfigEntry, RaadsradarCoordinator, RaadsradarData
from .entity import RaadsradarEntity
from .model import search_url

PARALLEL_UPDATES = 0


def _next_value(data: RaadsradarData) -> datetime | None:
    meeting = data.next_meeting
    return meeting.start if meeting else None


def _next_attrs(
    data: RaadsradarData, coordinator: RaadsradarCoordinator
) -> dict[str, Any]:
    meeting = data.next_meeting
    if meeting is None:
        return {"upcoming": 0}
    return {
        "title": meeting.kind,
        "url": meeting.url,
        "agenda": meeting.agenda,
        "upcoming": sum(1 for m in data.meetings if m.start >= meeting.start),
    }


def _docs_attrs(
    data: RaadsradarData, coordinator: RaadsradarCoordinator
) -> dict[str, Any]:
    return {
        "latest": [
            {k: v for k, v in d.as_attr().items() if k != "summary"}
            for d in data.documents[:MAX_LIST_ATTR]
        ],
        "days": coordinator.document_days,
        "search_url": search_url(coordinator.organization, entity_type="Document"),
    }


def _match_attrs(
    data: RaadsradarData, coordinator: RaadsradarCoordinator
) -> dict[str, Any]:
    return {
        "keywords": coordinator.keywords,
        "per_keyword": data.match_counts,
        "latest": [d.as_attr() for d in data.matches[:MAX_LIST_ATTR]],
        "days": coordinator.document_days,
    }


def _status_value(data: RaadsradarData) -> str | None:
    state = (data.source_status or {}).get("state")
    return state if state in SOURCE_STATES else None


def _status_attrs(
    data: RaadsradarData, coordinator: RaadsradarCoordinator
) -> dict[str, Any]:
    status = data.source_status or {}
    return {
        "last_success": status.get("lastSuccessAt"),
        "latest_past_meeting": status.get("latestPastContentDate"),
        "latest_meeting": status.get("latestContentDate"),
        "supplier": status.get("supplier"),
    }


@dataclass(frozen=True, kw_only=True)
class RaadsradarSensorDescription(SensorEntityDescription):
    """Describes a Council Radar NL sensor."""

    value_fn: Callable[[RaadsradarData], Any]
    attrs_fn: Callable[[RaadsradarData, RaadsradarCoordinator], dict[str, Any]]
    needs_keywords: bool = False


SENSORS: tuple[RaadsradarSensorDescription, ...] = (
    RaadsradarSensorDescription(
        key="next_meeting",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=_next_value,
        attrs_fn=_next_attrs,
    ),
    RaadsradarSensorDescription(
        key="recent_documents",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: d.documents_total,
        attrs_fn=_docs_attrs,
    ),
    RaadsradarSensorDescription(
        key="keyword_matches",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda d: len(d.matches),
        attrs_fn=_match_attrs,
        needs_keywords=True,
    ),
    RaadsradarSensorDescription(
        key="source_status",
        device_class=SensorDeviceClass.ENUM,
        options=list(SOURCE_STATES),
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=_status_value,
        attrs_fn=_status_attrs,
    ),
)


class RaadsradarSensor(RaadsradarEntity, SensorEntity):
    """A sensor of one organisation."""

    entity_description: RaadsradarSensorDescription

    def __init__(
        self,
        coordinator: RaadsradarCoordinator,
        description: RaadsradarSensorDescription,
    ) -> None:
        """Initialise the sensor."""
        super().__init__(coordinator, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the state."""
        return self.entity_description.value_fn(self.coordinator.data)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return compact attributes."""
        return self.entity_description.attrs_fn(self.coordinator.data, self.coordinator)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: RaadsradarConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensors."""
    coordinator = entry.runtime_data
    async_add_entities(
        RaadsradarSensor(coordinator, d)
        for d in SENSORS
        if not d.needs_keywords or coordinator.keywords
    )
