"""Small client for the OpenBesluitvorming API.

Documented at https://openbesluitvorming.nl/docs/api: no key, read-only,
60 units per minute per client. A 429 carries Retry-After; it is respected.
A 503 with Retry-After (``search_busy``: all slots for phrase searches are
taken) is retried once in the same way.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import aiohttp

from .const import API_BASE

TIMEOUT = aiohttp.ClientTimeout(total=30)
MAX_RETRY_AFTER = 30  # seconds; longer waits fail the poll instead


class ApiError(Exception):
    """The API could not be reached or answered with an error."""

    def __init__(self, message: str, code: str | None = None) -> None:
        """Initialise with the machine-readable error code when there is one."""
        super().__init__(message)
        self.code = code


class RateLimitedError(ApiError):
    """The rate limit was hit and the wait is too long for this poll."""


@dataclass
class RateLimit:
    """The last rate-limit headers."""

    limit: int | None = None
    remaining: int | None = None
    reset: int | None = None


def entity_quote(entity_id: str) -> str:
    """URL-encode an entity id (they contain colons)."""
    return quote(entity_id, safe="")


class OpenBesluitvormingClient:
    """Read-only client."""

    def __init__(
        self, session: aiohttp.ClientSession, user_agent: str, base: str = API_BASE
    ) -> None:
        """Initialise the client."""
        self._session = session
        self._base = base.rstrip("/")
        self._headers = {"User-Agent": user_agent, "Accept": "application/json"}
        self.rate = RateLimit()
        self.requests = 0

    async def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        url = f"{self._base}{path}"
        for attempt in range(2):
            self.requests += 1
            try:
                async with self._session.get(
                    url, params=params, headers=self._headers, timeout=TIMEOUT
                ) as resp:
                    self._read_rate(resp.headers)
                    retry_after = _int(resp.headers.get("Retry-After"))
                    if attempt == 0 and (
                        resp.status == 429
                        or (resp.status == 503 and retry_after is not None)
                    ):
                        wait = retry_after or 5
                        if wait <= MAX_RETRY_AFTER:
                            await asyncio.sleep(wait)
                            continue
                        if resp.status == 429:
                            raise RateLimitedError("rate limited", "rate_limited")
                    try:
                        data = await resp.json(content_type=None)
                    except (aiohttp.ContentTypeError, ValueError) as err:
                        raise ApiError(f"invalid JSON ({resp.status})") from err
                    if resp.status >= 400:
                        code = data.get("code") if isinstance(data, dict) else None
                        if resp.status == 429:
                            raise RateLimitedError("rate limited", code)
                        raise ApiError(f"HTTP {resp.status}", code)
                    return data
            except (aiohttp.ClientError, TimeoutError) as err:
                raise ApiError(f"connection error: {err}") from err
        raise RateLimitedError("rate limited", "rate_limited")  # pragma: no cover

    def _read_rate(self, headers: Any) -> None:
        self.rate = RateLimit(
            _int(headers.get("RateLimit-Limit")),
            _int(headers.get("RateLimit-Remaining")),
            _int(headers.get("RateLimit-Reset")),
        )

    async def sources(self) -> list[dict[str, Any]]:
        """Return the implemented, non-aggregate sources."""
        data = await self._get("/api/sources", {"implemented": "true"})
        return [
            s
            for s in (data or {}).get("sources", [])
            if s.get("key") and not s.get("isAggregate")
        ]

    async def search(self, **params: Any) -> dict[str, Any]:
        """Run a search; parameters as documented (query, organization, ...)."""
        clean = {k: v for k, v in params.items() if v not in (None, "")}
        data = await self._get("/api/search", clean)
        if not isinstance(data, dict):
            raise ApiError("unexpected search answer")
        return data

    async def entity(self, entity_id: str) -> dict[str, Any]:
        """Return the detail of one entity."""
        data = await self._get(f"/api/entities/{entity_quote(entity_id)}")
        if not isinstance(data, dict):
            raise ApiError("unexpected entity answer")
        return data

    async def status(self, source: str | None = None) -> dict[str, Any]:
        """Return the import status of one source, or of all sources (large).

        With a source key the API answers with only that source (about 1 kB
        instead of several hundred kB).
        """
        data = await self._get("/api/status", {"source": source} if source else None)
        if not isinstance(data, dict):
            raise ApiError("unexpected status answer")
        return data


def _int(value: Any) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
