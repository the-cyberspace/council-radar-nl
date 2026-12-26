"""Tests for setup, the coordinator and the entities."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant.common import async_fire_time_changed

from custom_components.raadsradar.api import ApiError
from custom_components.raadsradar.diagnostics import async_get_config_entry_diagnostics

from .conftest import ORG, FakeApi, document, entry_for, meeting, setup

CAL = "calendar.gemeente_voorbeeldstad_meetings"
NEXT = "sensor.gemeente_voorbeeldstad_next_meeting"
DOCS = "sensor.gemeente_voorbeeldstad_recent_documents"
MATCH = "sensor.gemeente_voorbeeldstad_keyword_matches"
STATUS = "sensor.gemeente_voorbeeldstad_source_status"
EVENT = "event.gemeente_voorbeeldstad_new_item"


async def _poll(hass: HomeAssistant) -> None:
    async_fire_time_changed(
        hass, dt_util.utcnow() + timedelta(minutes=61), fire_all=True
    )
    await hass.async_block_till_done()


async def test_setup_and_entities(hass: HomeAssistant, api: FakeApi) -> None:
    """All entities appear with the expected states."""
    entry = entry_for()
    await setup(hass, entry)
    assert entry.state is ConfigEntryState.LOADED

    nxt = hass.states.get(NEXT)
    assert nxt is not None
    assert nxt.attributes["title"] == "Commissie ruimte"
    assert nxt.attributes["agenda"] == ["1. Opening", "Zonnepark Noord", "3. Sluiting"]
    assert nxt.attributes["url"] == "https://voorbeeldstad.example.org/vergadering/2"
    assert nxt.attributes["upcoming"] == 2

    docs = hass.states.get(DOCS)
    assert docs.state == "2"
    assert docs.attributes["latest"][0]["title"] == "Raadsvoorstel 10.pdf"
    assert "summary" not in docs.attributes["latest"][0]

    match = hass.states.get(MATCH)
    assert match.state == "2"  # the meeting hit is not counted
    assert match.attributes["per_keyword"] == {
        "zonnepark": 1,
        '"sociale huurwoningen"': 1,
    }
    assert match.attributes["latest"][0]["summary"] == "Over het zonnepark & meer (20)"

    status = hass.states.get(STATUS)
    assert status.state == "ok"
    assert status.attributes["supplier"] == "notubiz"

    cal = hass.states.get(CAL)
    assert cal.attributes["message"] == "Commissie ruimte"
    # The first poll only sets the baseline: no events.
    assert hass.states.get(EVENT).state == "unknown"


async def test_calendar_events(hass: HomeAssistant, api: FakeApi) -> None:
    """The calendar returns meetings in a window."""
    await setup(hass, entry_for())
    start = dt_util.utcnow() - timedelta(days=30)
    end = dt_util.utcnow() + timedelta(days=30)
    result = await hass.services.async_call(
        "calendar",
        "get_events",
        {"entity_id": CAL, "start_date_time": start, "end_date_time": end},
        blocking=True,
        return_response=True,
    )
    events = result[CAL]["events"]
    assert [e["summary"] for e in events] == [
        "Gemeenteraad",
        "Commissie ruimte",
        "Gemeenteraad",
    ]
    assert events[1]["description"].startswith("1. Opening")
    assert events[1]["description"].endswith("/vergadering/2")
    assert events[0]["description"].startswith("https://openbesluitvorming.nl/")


async def test_new_items_fire_events(hass: HomeAssistant, api: FakeApi) -> None:
    """A new match and a new meeting fire once; a new keyword starts silently."""
    entry = entry_for()
    await setup(hass, entry)
    fired: list[str] = []
    attrs: list[dict] = []

    def _listen(event) -> None:
        if event.data["entity_id"] == EVENT:
            fired.append(event.data["new_state"].attributes.get("event_type"))
            attrs.append(dict(event.data["new_state"].attributes))

    hass.bus.async_listen("state_changed", _listen)
    api.keyword_hits["zonnepark"].append(document(30, 0, "Brief"))
    api.meetings.append(meeting(5, 20, "gemeenteraad"))
    api.meetings.append(meeting(6, -5))  # new but in the past: no event
    await _poll(hass)
    assert sorted(fired) == ["keyword_match", "meeting_published"]
    match = next(a for a in attrs if a["event_type"] == "keyword_match")
    assert match["title"] == "Brief 30.pdf"
    assert match["keyword"] == "zonnepark"
    assert match["organization"] == "Gemeente Voorbeeldstad"
    published = next(a for a in attrs if a["event_type"] == "meeting_published")
    assert published["title"] == "Gemeenteraad"

    fired.clear()
    await _poll(hass)
    assert fired == []


async def test_new_keyword_is_silent(hass: HomeAssistant, api: FakeApi) -> None:
    """Matches of a keyword added later do not fire."""
    entry = entry_for("zonnepark")
    await setup(hass, entry)
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, "keywords": 'zonnepark, "sociale huurwoningen"'},
    )
    await hass.async_block_till_done()
    assert hass.states.get(EVENT).state == "unknown"
    assert hass.states.get(MATCH).state == "2"


async def test_no_keywords_no_match_sensor(hass: HomeAssistant, api: FakeApi) -> None:
    """Without keywords there is no match sensor."""
    await setup(hass, entry_for(""))
    assert hass.states.get(MATCH) is None
    assert er.async_get(hass).async_get(NEXT) is not None


async def test_failures(hass: HomeAssistant, api: FakeApi) -> None:
    """A failing first poll retries; later failures make entities unavailable."""
    api.fail = ApiError("down", "search_failed")
    entry = entry_for()
    entry.add_to_hass(hass)
    await hass.config_entries.async_setup(entry.entry_id)
    assert entry.state is ConfigEntryState.SETUP_RETRY

    api.fail = None
    api.status_fail = ApiError("status down")
    api.entity.side_effect = ApiError("detail down")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.LOADED
    assert hass.states.get(STATUS).state == "unknown"
    assert hass.states.get(NEXT).attributes["agenda"] == []

    api.fail = ApiError("down", "search_failed")
    await _poll(hass)
    assert hass.states.get(NEXT).state == "unavailable"
    assert entry.runtime_data.last_error == "search_failed down"


async def test_failing_keyword_keeps_last_answer(
    hass: HomeAssistant, api: FakeApi
) -> None:
    """One refused phrase search keeps its last matches; entities stay available."""
    entry = entry_for()
    await setup(hass, entry)
    assert hass.states.get(MATCH).state == "2"

    api.keyword_fail['"sociale huurwoningen"'] = ApiError("busy", "search_busy")
    await _poll(hass)
    assert hass.states.get(MATCH).state == "2"
    assert hass.states.get(NEXT).state != "unavailable"
    assert entry.runtime_data.keyword_errors == 1
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["keyword_search_errors"] == 1


async def test_unread_keyword_stays_quiet(hass: HomeAssistant, api: FakeApi) -> None:
    """A keyword that never answered starts quietly once its search works."""
    api.keyword_fail["zonnepark"] = ApiError("timeout", "search_timeout")
    entry = entry_for()
    await setup(hass, entry)
    assert hass.states.get(MATCH).state == "1"
    fired = hass.states.get(EVENT).state

    api.keyword_fail.clear()
    await _poll(hass)
    assert hass.states.get(MATCH).state == "2"
    assert hass.states.get(EVENT).state == fired  # old matches do not fire

    api.keyword_hits["zonnepark"].append(document(30, -1, "Nieuw besluit"))
    await _poll(hass)
    assert hass.states.get(EVENT).attributes["event_type"] == "keyword_match"


async def test_agenda_cache_and_status_interval(
    hass: HomeAssistant, api: FakeApi
) -> None:
    """The agenda is reused between polls; a failed refresh keeps it; status is read rarely."""
    await setup(hass, entry_for())
    assert api.entity.await_count == 2  # both upcoming meetings
    assert api.status_calls == 1
    assert api.status_source == ORG  # only this body
    await _poll(hass)
    assert api.entity.await_count == 2
    assert api.status_calls == 1
    api.entity.side_effect = ApiError("detail down")
    for _ in range(6):
        await _poll(hass)
    assert hass.states.get(NEXT).attributes["agenda"][0] == "1. Opening"


async def test_no_upcoming_meeting(hass: HomeAssistant, api: FakeApi) -> None:
    """Without a future meeting the sensor and calendar are empty."""
    api.meetings = [meeting(1, -10)]
    api.status_data = {"sources": [{"sourceKey": ORG, "state": "weird"}]}
    await setup(hass, entry_for())
    assert hass.states.get(NEXT).state == "unknown"
    assert hass.states.get(NEXT).attributes["upcoming"] == 0
    assert hass.states.get(CAL).state == "off"
    assert hass.states.get(STATUS).state == "unknown"


async def test_diagnostics_and_unload(hass: HomeAssistant, api: FakeApi) -> None:
    """Diagnostics hide the keywords; unload and remove work."""
    entry = entry_for()
    await setup(hass, entry)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["entry"]["options"]["keywords"] == "2 keyword(s)"
    assert diag["meetings"] == 3
    assert diag["rate_limit"]["remaining"] == 55
    assert await hass.config_entries.async_remove(entry.entry_id)


async def test_generic_title_uses_portal_name(
    hass: HomeAssistant, api: FakeApi
) -> None:
    """A dated title without a kind takes the name from the portal link."""
    stamp = (dt_util.utcnow() + timedelta(days=4)).strftime("%Y-%m-%d %H:%M:%S")
    api.meetings = [
        {
            "entityId": f"meeting:notubiz:gemeente:{ORG}:9",
            "title": f"Vergadering {stamp}",
            "sortDate": (dt_util.utcnow() + timedelta(days=4)).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
        }
    ]
    api.detail = {
        "sourceUrl": "https://voorbeeldstad.example.org/vergadering/9/Commissie+Ruimte%2C+wonen",
        "agenda": [],
    }
    await setup(hass, entry_for())
    state = hass.states.get(NEXT)
    assert state.attributes["title"] == "Commissie Ruimte, wonen"
    assert state.attributes["agenda"] == []


async def test_document_total(hass: HomeAssistant, api: FakeApi) -> None:
    """The count uses the API total beyond the first page, never less than the page."""
    api.total_override = 250
    await setup(hass, entry_for())
    assert hass.states.get(DOCS).state == "250"
    api.total_override = None
    await _poll(hass)
    assert hass.states.get(DOCS).state == "2"
