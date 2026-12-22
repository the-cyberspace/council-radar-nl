"""Council Radar NL: council meetings, documents and keyword alerts for Dutch public bodies."""

from __future__ import annotations

from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.loader import async_get_integration

from .api import OpenBesluitvormingClient
from .const import DOMAIN, PROJECT_URL, STORAGE_VERSION, USER_AGENT_NAME
from .coordinator import RaadsradarConfigEntry, RaadsradarCoordinator

PLATFORMS: list[Platform] = [Platform.CALENDAR, Platform.EVENT, Platform.SENSOR]


async def async_user_agent(hass: HomeAssistant) -> str:
    """Return a User-Agent with project name and contact address, as the API asks."""
    integration = await async_get_integration(hass, DOMAIN)
    return f"{USER_AGENT_NAME}/{integration.version} (+{PROJECT_URL})"


async def async_setup_entry(hass: HomeAssistant, entry: RaadsradarConfigEntry) -> bool:
    """Set up one organisation from a config entry."""
    client = OpenBesluitvormingClient(
        async_get_clientsession(hass), await async_user_agent(hass)
    )
    coordinator = RaadsradarCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(
    hass: HomeAssistant, entry: RaadsradarConfigEntry
) -> None:
    """Reload after the options changed."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: RaadsradarConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: RaadsradarConfigEntry) -> None:
    """Remove the stored list of seen items."""
    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
