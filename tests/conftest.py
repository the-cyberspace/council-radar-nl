"""Fixtures for Council Radar NL tests.

All data is synthetic: a made-up municipality 'Voorbeeldstad', example titles
and ids. Nothing is read from the network.
"""

from __future__ import annotations

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant.common import MockConfigEntry

from custom_components.raadsradar.api import RateLimit
from custom_components.raadsradar.const import (
    CONF_DOCUMENT_DAYS,
    CONF_KEYWORDS,
    CONF_LOOKAHEAD_DAYS,
    CONF_ORGANIZATION,
    CONF_SCAN_INTERVAL,
    DOMAIN,
)

ORG = "voorbeeldstad"
NOW = datetime.now(UTC).replace(microsecond=0)


def iso(days: float) -> str:
    """Return an API timestamp relative to now."""
    return (NOW + timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
    """Enable custom integrations."""


SOURCES = [
    {
        "key": "all_ibabs",
        "label": "Alle iBabs-bronnen",
        "organizationType": "verzameling",
        "isAggregate": True,
    },
    {
        "key": ORG,
        "label": "Voorbeeldstad",
        "organizationType": "gemeente",
        "supplier": "notubiz",
    },
    {
        "key": "rivierland",
        "label": "Rivierland",
        "organizationType": "waterschap",
        "supplier": "ibabs",
    },
    {
        "key": "provincie-x",
        "label": "Provincie X",
        "organizationType": "provincie",
        "supplier": "ibabs",
    },
]


def meeting(n: int, days: float, kind: str = "gemeenteraad") -> dict[str, Any]:
    """Return a meeting search result."""
    stamp = iso(days)
    return {
        "entityId": f"meeting:notubiz:gemeente:{ORG}:{n}",
        "entityType": "Meeting",
        "title": f"Vergadering - {kind} - {stamp}",
        "sortDate": stamp,
    }


def document(
    n: int, days: float, title: str = "Raadsvoorstel", **extra: Any
) -> dict[str, Any]:
    """Return a document search result."""
    return {
        "entityId": f"document:notubiz:gemeente:{ORG}:{n}",
        "entityType": "Document",
        "title": f"{title} {n}.pdf",
        "sortDate": iso(days),
        "summaryHtml": f"Over het <b>zonnepark</b> &amp; meer ({n})",
        "downloadUrl": f"https://files.example.org/{n}.pdf",
        **extra,
    }


class FakeApi:
    """Stands in for OpenBesluitvormingClient; edit the lists in a test."""

    def __init__(self) -> None:
        """Initialise with a default world."""
        self.meetings = [
            meeting(1, -10),
            meeting(2, 3, "commissie ruimte"),
            meeting(3, 10),
        ]
        self.documents = [document(10, -2), document(11, 3)]
        self.keyword_hits: dict[str, list[dict[str, Any]]] = {
            "zonnepark": [document(20, -1, "Zienswijze"), meeting(4, -1)],
            '"sociale huurwoningen"': [document(21, -3, "Motie")],
        }
        self.detail = {
            "entityId": f"meeting:notubiz:gemeente:{ORG}:2",
            "sourceUrl": "https://voorbeeldstad.example.org/vergadering/2",
            "agenda": [
                {"title": "Sluiting", "order": 3, "number": "3"},
                {"title": "Opening", "order": 1, "number": "1"},
                {"title": "Zonnepark Noord", "order": 2},
                {"order": 4},
            ],
        }
        self.status_data: dict[str, Any] = {
            "sources": [
                {"sourceKey": "other", "state": "failing"},
                {
                    "sourceKey": ORG,
                    "state": "ok",
                    "lastSuccessAt": iso(-0.2),
                    "latestPastContentDate": iso(-2),
                    "supplier": "notubiz",
                    "lastErrorMessage": "not kept",
                },
            ]
        }
        self.calls: list[dict[str, Any]] = []
        self.requests = 0
        self.rate = RateLimit(60, 55, 3)
        self.sources = AsyncMock(
            return_value=[s for s in SOURCES if not s.get("isAggregate")]
        )
        self.entity = AsyncMock(side_effect=lambda _id: self.detail)
        self.fail: Exception | None = None
        self.keyword_fail: dict[str, Exception] = {}
        self.total_override: int | None = 2
        self.status_fail: Exception | None = None
        self.status_calls = 0
        self.status_source: str | None = None

    async def status(self, source: str | None = None) -> dict[str, Any]:
        """Answer the status endpoint (the coordinator asks for one source)."""
        self.status_calls += 1
        self.status_source = source
        if self.status_fail:
            raise self.status_fail
        return self.status_data

    async def search(self, **params: Any) -> dict[str, Any]:
        """Answer a search like the API."""
        self.calls.append(params)
        if self.fail:
            raise self.fail
        if params.get("entityType") == "Meeting":
            results = self.meetings
        elif params.get("entityType") == "Document":
            results = self.documents
        elif "query" in params:
            if params["query"] in self.keyword_fail:
                raise self.keyword_fail[params["query"]]
            results = self.keyword_hits.get(params["query"], [])
        else:
            results = self.meetings[:1]
        total = (
            self.total_override
            if params.get("entityType") == "Document"
            else len(results)
        )
        return {"results": results, "totalCount": total}


@pytest.fixture
def api() -> Generator[FakeApi]:
    """Patch the client class everywhere it is created."""
    fake = FakeApi()

    def factory(*_args: Any, **_kw: Any) -> FakeApi:
        return fake

    with (
        patch(
            "custom_components.raadsradar.OpenBesluitvormingClient", side_effect=factory
        ),
        patch(
            "custom_components.raadsradar.config_flow.OpenBesluitvormingClient",
            side_effect=factory,
        ),
    ):
        yield fake


def entry_for(keywords: str = 'zonnepark, "sociale huurwoningen"') -> MockConfigEntry:
    """Return a config entry for Voorbeeldstad."""
    return MockConfigEntry(
        domain=DOMAIN,
        title="Gemeente Voorbeeldstad",
        unique_id=ORG,
        data={CONF_ORGANIZATION: ORG},
        options={
            CONF_KEYWORDS: keywords,
            CONF_SCAN_INTERVAL: 60,
            CONF_LOOKAHEAD_DAYS: 60,
            CONF_DOCUMENT_DAYS: 14,
        },
    )


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    """Add and set up an entry."""
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
