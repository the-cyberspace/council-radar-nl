"""Tests for the API client."""

from __future__ import annotations

from unittest.mock import patch

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
import pytest
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from custom_components.raadsradar.api import (
    ApiError,
    OpenBesluitvormingClient,
    RateLimitedError,
)

BASE = "https://openbesluitvorming.nl"


async def test_search_and_rate(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A search sends the parameters and the User-Agent and reads the rate headers."""
    aioclient_mock.get(
        f"{BASE}/api/search",
        json={"results": []},
        headers={
            "RateLimit-Limit": "60",
            "RateLimit-Remaining": "59",
            "RateLimit-Reset": "1",
        },
    )
    client = OpenBesluitvormingClient(async_get_clientsession(hass), "ua/1")
    assert await client.search(organization="x", query="", limit=1) == {"results": []}
    url, headers = aioclient_mock.mock_calls[0][1], aioclient_mock.mock_calls[0][3]
    assert url.query == {"organization": "x", "limit": "1"}
    assert headers["User-Agent"] == "ua/1"
    assert client.rate.remaining == 59
    assert client.requests == 1


async def test_sources_status_entity(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """Aggregates are dropped; entity ids are encoded."""
    aioclient_mock.get(
        f"{BASE}/api/sources",
        json={"sources": [{"key": "a"}, {"key": "all", "isAggregate": True}, {}]},
    )
    aioclient_mock.get(f"{BASE}/api/status", json={"sources": []})
    aioclient_mock.get(f"{BASE}/api/entities/meeting%3Ax%3A1", json={"agenda": []})
    client = OpenBesluitvormingClient(async_get_clientsession(hass), "ua")
    assert await client.sources() == [{"key": "a"}]
    assert await client.status() == {"sources": []}
    assert await client.entity("meeting:x:1") == {"agenda": []}


async def test_status_one_source(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A source key is sent as ?source= so only that source comes back."""
    aioclient_mock.get(
        f"{BASE}/api/status?source=haarlem",
        json={"sources": [{"sourceKey": "haarlem", "state": "ok"}]},
    )
    client = OpenBesluitvormingClient(async_get_clientsession(hass), "ua")
    data = await client.status("haarlem")
    assert data["sources"][0]["sourceKey"] == "haarlem"
    assert str(aioclient_mock.mock_calls[-1][1]).endswith("/api/status?source=haarlem")


async def test_errors(hass: HomeAssistant, aioclient_mock: AiohttpClientMocker) -> None:
    """Errors carry the API code; wrong shapes and bad JSON fail."""
    aioclient_mock.get(
        f"{BASE}/api/search", status=400, json={"code": "unknown_organization"}
    )
    aioclient_mock.get(f"{BASE}/api/status", json=[1])
    aioclient_mock.get(f"{BASE}/api/entities/x", text="<html>")
    aioclient_mock.get(f"{BASE}/api/sources", exc=aiohttp.ClientError("down"))
    client = OpenBesluitvormingClient(async_get_clientsession(hass), "ua")
    with pytest.raises(ApiError) as err:
        await client.search(organization="nope")
    assert err.value.code == "unknown_organization"
    with pytest.raises(ApiError):
        await client.status()
    with pytest.raises(ApiError):
        await client.entity("x")
    with pytest.raises(ApiError):
        await client.sources()


async def test_search_shape(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A search answer that is not an object fails."""
    aioclient_mock.get(f"{BASE}/api/search", json=[])
    aioclient_mock.get(f"{BASE}/api/entities/y", json=[])
    client = OpenBesluitvormingClient(async_get_clientsession(hass), "ua")
    with pytest.raises(ApiError):
        await client.search(query="a")
    with pytest.raises(ApiError):
        await client.entity("y")


async def test_rate_limit_retry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A short Retry-After is waited for once; a long one fails the call."""
    aioclient_mock.get(
        f"{BASE}/api/search",
        status=429,
        json={"code": "rate_limited"},
        headers={"Retry-After": "1"},
    )
    client = OpenBesluitvormingClient(async_get_clientsession(hass), "ua")
    with (
        patch("custom_components.raadsradar.api.asyncio.sleep") as sleep,
        pytest.raises(RateLimitedError),
    ):
        await client.search(query="a")
    sleep.assert_awaited_once_with(1)
    assert client.requests == 2

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"{BASE}/api/search", status=429, json={}, headers={"Retry-After": "120"}
    )
    with pytest.raises(RateLimitedError):
        await client.search(query="b")


async def test_search_busy_retry(
    hass: HomeAssistant, aioclient_mock: AiohttpClientMocker
) -> None:
    """A 503 with Retry-After (search_busy) is retried once; without it, it fails."""
    aioclient_mock.get(
        f"{BASE}/api/search",
        status=503,
        json={"code": "search_busy"},
        headers={"Retry-After": "2"},
    )
    client = OpenBesluitvormingClient(async_get_clientsession(hass), "ua")
    with (
        patch("custom_components.raadsradar.api.asyncio.sleep") as sleep,
        pytest.raises(ApiError) as err,
    ):
        await client.search(query='"a b"')
    sleep.assert_awaited_once_with(2)
    assert client.requests == 2
    assert err.value.code == "search_busy"
    assert not isinstance(err.value, RateLimitedError)

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"{BASE}/api/search",
        status=503,
        json={"code": "search_busy"},
        headers={"Retry-After": "300"},
    )
    with pytest.raises(ApiError) as err:
        await client.search(query='"c d"')
    assert err.value.code == "search_busy"

    aioclient_mock.clear_requests()
    aioclient_mock.get(f"{BASE}/api/search", status=503, json={"code": "x"})
    with (
        patch("custom_components.raadsradar.api.asyncio.sleep") as sleep,
        pytest.raises(ApiError),
    ):
        await client.search(query="e")
    sleep.assert_not_awaited()
