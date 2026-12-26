"""Diagnostics for Council Radar NL. Only public data; keywords are counted, not shown."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.core import HomeAssistant

from .coordinator import RaadsradarConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: RaadsradarConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    data = coordinator.data
    options = dict(entry.options)
    if "keywords" in options:
        options["keywords"] = f"{len(coordinator.keywords)} keyword(s)"
    return {
        "entry": {"data": dict(entry.data), "options": options},
        "requests": coordinator.client.requests,
        "rate_limit": asdict(coordinator.client.rate),
        "last_error": coordinator.last_error,
        "keyword_search_errors": coordinator.keyword_errors,
        "poll": data.poll,
        "meetings": len(data.meetings),
        "documents": len(data.documents),
        "matches": len(data.matches),
        "source_status": data.source_status,
    }
