"""Tests for the config and options flow."""

from __future__ import annotations

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.raadsradar.api import ApiError
from custom_components.raadsradar.config_flow import source_title
from custom_components.raadsradar.const import DOMAIN

from .conftest import ORG, FakeApi, entry_for, setup


async def test_user_flow(hass: HomeAssistant, api: FakeApi) -> None:
    """Pick a municipality with keywords."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["description_placeholders"] == {"count": "3"}
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"organization": ORG, "keywords": "zonnepark\nzonnepark, Dorpsstraat"},
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Gemeente Voorbeeldstad"
    assert result["data"] == {"organization": ORG}
    assert result["options"]["keywords"] == "zonnepark, Dorpsstraat"
    await hass.async_block_till_done()


async def test_user_flow_errors(hass: HomeAssistant, api: FakeApi) -> None:
    """A failing test search shows an error; a duplicate aborts."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    api.fail = ApiError("down")
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"organization": ORG}
    )
    assert result["errors"] == {"base": "cannot_connect"}

    api.fail = None
    hass.config_entries.flow.async_abort(result["flow_id"])
    await setup(hass, entry_for())
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"organization": ORG}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_user_flow_no_sources(hass: HomeAssistant, api: FakeApi) -> None:
    """No connection or an empty list aborts."""
    api.sources.side_effect = ApiError("down")
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["reason"] == "cannot_connect"
    api.sources.side_effect = None
    api.sources.return_value = []
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["reason"] == "cannot_connect"


def test_source_title() -> None:
    """Titles name the kind of body once."""
    assert (
        source_title({"label": "Rivierland", "organizationType": "waterschap"})
        == "Waterschap Rivierland"
    )
    assert (
        source_title({"label": "Provincie X", "organizationType": "provincie"})
        == "Provincie X"
    )
    assert source_title({"key": "k"}) == "k"


async def test_options(hass: HomeAssistant, api: FakeApi) -> None:
    """Options are stored as numbers and cleaned keywords, then the entry reloads."""
    entry = entry_for()
    await setup(hass, entry)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "keywords": "a; b; a",
            "scan_interval": 120.0,
            "lookahead_days": 30.0,
            "document_days": 7.0,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert dict(entry.options) == {
        "keywords": "a, b",
        "scan_interval": 120,
        "lookahead_days": 30,
        "document_days": 7,
    }
    assert entry.runtime_data.keywords == ["a", "b"]
