"""Coordinator for Council Radar NL: one organisation per config entry."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import ApiError, OpenBesluitvormingClient
from .const import (
    CONF_DOCUMENT_DAYS,
    CONF_KEYWORDS,
    CONF_LOOKAHEAD_DAYS,
    CONF_ORGANIZATION,
    CONF_SCAN_INTERVAL,
    DEFAULT_DOCUMENT_DAYS,
    DEFAULT_LOOKAHEAD_DAYS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_KEYWORD_MATCH,
    EVENT_MEETING_PUBLISHED,
    MAX_AGENDA_ITEMS,
    MAX_SEEN,
    PAST_DAYS,
    STATUS_INTERVAL_HOURS,
    STORAGE_VERSION,
)
from .model import (
    GENERIC_KIND,
    Document,
    Meeting,
    agenda_titles,
    kind_from_source_url,
    parse_document,
    parse_keywords,
    parse_meeting,
    search_url,
)

_LOGGER = logging.getLogger(__name__)

type RaadsradarConfigEntry = ConfigEntry[RaadsradarCoordinator]

# Refresh agendas every this many polls (agendas grow); read at most
# MAX_DETAILS upcoming meetings (one request each, cached).
AGENDA_REFRESH_POLLS = 6
MAX_DETAILS = 8


@dataclass
class RaadsradarData:
    """What the entities show."""

    poll: int
    meetings: list[Meeting] = field(default_factory=list)
    documents: list[Document] = field(default_factory=list)
    documents_total: int = 0
    matches: list[Document] = field(default_factory=list)
    match_counts: dict[str, int] = field(default_factory=dict)
    events: list[tuple[str, dict[str, Any]]] = field(default_factory=list)
    source_status: dict[str, Any] | None = None

    @property
    def next_meeting(self) -> Meeting | None:
        """Return the first meeting that has not started yet."""
        now = dt_util.utcnow()
        return next((m for m in self.meetings if m.start >= now), None)


class RaadsradarCoordinator(DataUpdateCoordinator[RaadsradarData]):
    """Poll one organisation."""

    config_entry: RaadsradarConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: RaadsradarConfigEntry,
        client: OpenBesluitvormingClient,
    ) -> None:
        """Initialise the coordinator."""
        options = entry.options
        minutes = int(options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(minutes=minutes),
        )
        self.client = client
        self.organization: str = entry.data[CONF_ORGANIZATION]
        self.keywords = parse_keywords(options.get(CONF_KEYWORDS, ""))
        self.lookahead = int(options.get(CONF_LOOKAHEAD_DAYS, DEFAULT_LOOKAHEAD_DAYS))
        self.document_days = int(options.get(CONF_DOCUMENT_DAYS, DEFAULT_DOCUMENT_DAYS))
        self.store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}"
        )
        self._state: dict[str, Any] | None = None
        self._poll = 0
        self._details: dict[str, tuple[int, list[str], str | None]] = {}
        self._status: dict[str, Any] | None = None
        self._status_at: datetime | None = None
        self.last_error: str | None = None
        # Last good answer per keyword, and the keywords that have none yet.
        self._keyword_cache: dict[str, list[Document]] = {}
        self._keywords_unread: set[str] = set()
        self.keyword_errors = 0

    async def _load_state(self) -> dict[str, Any]:
        if self._state is None:
            stored = await self.store.async_load() or {}
            self._state = {
                "baseline": bool(stored.get("baseline")),
                "keywords": list(stored.get("keywords", [])),
                "matches": list(stored.get("matches", [])),
                "meetings": list(stored.get("meetings", [])),
            }
        return self._state

    async def _async_update_data(self) -> RaadsradarData:
        state = await self._load_state()
        today = dt_util.now().date()
        try:
            meetings = await self._meetings(today)
            documents, documents_total = await self._documents(today)
            per_keyword = {
                kw: await self._keyword_or_last(kw, today) for kw in self.keywords
            }
        except ApiError as err:
            self.last_error = f"{err.code or ''} {err}".strip()
            raise UpdateFailed(f"OpenBesluitvorming: {err}") from err
        self.last_error = None
        self._poll += 1

        await self._attach_details(meetings)
        await self._refresh_status()

        matches: list[Document] = []
        seen_ids: set[str] = set()
        for docs in per_keyword.values():
            for doc in docs:
                if doc.entity_id not in seen_ids:
                    seen_ids.add(doc.entity_id)
                    matches.append(doc)
        matches.sort(
            key=lambda d: d.date or datetime.min.replace(tzinfo=dt_util.UTC),
            reverse=True,
        )

        events = self._new_events(state, meetings, per_keyword)
        await self._save_state(state, meetings, per_keyword)

        return RaadsradarData(
            poll=self._poll,
            meetings=meetings,
            documents=documents,
            documents_total=documents_total,
            matches=matches,
            match_counts={kw: len(docs) for kw, docs in per_keyword.items()},
            events=events,
            source_status=self._status,
        )

    async def _meetings(self, today: Any) -> list[Meeting]:
        data = await self.client.search(
            organization=self.organization,
            entityType="Meeting",
            dateFrom=(today - timedelta(days=PAST_DAYS)).isoformat(),
            dateTo=(today + timedelta(days=self.lookahead)).isoformat(),
            sort="date_asc",
            limit=100,
        )
        out = [parse_meeting(r, self.organization) for r in data.get("results", [])]
        meetings = [m for m in out if m is not None]
        meetings.sort(key=lambda m: m.start)
        return meetings

    async def _documents(self, today: Any) -> tuple[list[Document], int]:
        data = await self.client.search(
            organization=self.organization,
            entityType="Document",
            dateFrom=(today - timedelta(days=self.document_days)).isoformat(),
            dateTo=(today + timedelta(days=self.lookahead)).isoformat(),
            sort="date_desc",
            limit=100,
        )
        out = [parse_document(r, self.organization) for r in data.get("results", [])]
        docs = [d for d in out if d is not None]
        total = data.get("totalCount")
        # The page holds at most 100; the total counts all of them.
        return docs, total if isinstance(total, int) and total >= len(docs) else len(
            docs
        )

    async def _keyword_or_last(self, keyword: str, today: Any) -> list[Document]:
        """Search one keyword; when that search fails, keep its last answer.

        A phrase search can be refused on its own (503 ``search_busy`` or 504
        ``search_timeout``) while the rest of the API works, so one keyword
        must not make every entity unavailable.
        """
        try:
            docs = await self._keyword(keyword, today)
        except ApiError as err:
            self.keyword_errors += 1
            _LOGGER.debug("Keyword search failed, last answer kept: %s", err)
            if keyword not in self._keyword_cache:
                self._keywords_unread.add(keyword)
            return list(self._keyword_cache.get(keyword, []))
        self._keyword_cache[keyword] = docs
        self._keywords_unread.discard(keyword)
        return docs

    async def _keyword(self, keyword: str, today: Any) -> list[Document]:
        data = await self.client.search(
            query=keyword,
            organization=self.organization,
            dateFrom=(today - timedelta(days=self.document_days)).isoformat(),
            sort="date_desc",
            limit=24,
        )
        out = [
            parse_document(r, self.organization, keyword)
            for r in data.get("results", [])
            if r.get("entityType") != "Meeting"
        ]
        return [d for d in out if d is not None]

    async def _attach_details(self, meetings: list[Meeting]) -> None:
        """Read agenda and portal link of the next meetings; reuse between polls."""
        now = dt_util.utcnow()
        upcoming = [m for m in meetings if m.start >= now][:MAX_DETAILS]
        keep: dict[str, tuple[int, list[str], str | None]] = {}
        for meeting in upcoming:
            cached = self._details.get(meeting.entity_id)
            if cached is None or self._poll - cached[0] >= AGENDA_REFRESH_POLLS:
                try:
                    detail = await self.client.entity(meeting.entity_id)
                except ApiError as err:
                    _LOGGER.debug("Detail of %s not read: %s", meeting.entity_id, err)
                else:
                    source = detail.get("sourceUrl")
                    cached = (
                        self._poll,
                        agenda_titles(detail, MAX_AGENDA_ITEMS),
                        source if isinstance(source, str) else None,
                    )
            if cached is None:
                continue
            keep[meeting.entity_id] = cached
            meeting.agenda = list(cached[1])
            if cached[2]:
                meeting.url = cached[2]
                if meeting.kind == GENERIC_KIND:
                    meeting.kind = kind_from_source_url(cached[2]) or meeting.kind
        self._details = keep

    async def _refresh_status(self) -> None:
        """Read the import status of this source only (small answer)."""
        now = dt_util.utcnow()
        if self._status_at and now - self._status_at < timedelta(
            hours=STATUS_INTERVAL_HOURS
        ):
            return
        try:
            data = await self.client.status(self.organization)
        except ApiError as err:
            _LOGGER.debug("Status not read: %s", err)
            return
        self._status_at = now
        for source in data.get("sources", []):
            if source.get("sourceKey") == self.organization:
                keep = (
                    "state",
                    "lastSuccessAt",
                    "lastRunAt",
                    "lastRunStatus",
                    "latestContentDate",
                    "latestPastContentDate",
                    "lastIndexedAt",
                    "cbsId",
                    "supplier",
                )
                self._status = {k: source.get(k) for k in keep if k in source}
                return

    def _new_events(
        self,
        state: dict[str, Any],
        meetings: list[Meeting],
        per_keyword: dict[str, list[Document]],
    ) -> list[tuple[str, dict[str, Any]]]:
        """Return the events for matches and meetings not seen before."""
        if not state["baseline"]:
            return []
        events: list[tuple[str, dict[str, Any]]] = []
        known_keywords = {k.lower() for k in state["keywords"]}
        seen_matches = set(state["matches"])
        fired: set[str] = set()
        for keyword, docs in per_keyword.items():
            if keyword.lower() not in known_keywords:
                continue  # a new keyword starts silently
            for doc in docs:
                if doc.entity_id in seen_matches or doc.entity_id in fired:
                    continue
                fired.add(doc.entity_id)
                attrs = doc.as_attr()
                attrs["organization"] = self.config_entry.title
                attrs["search_url"] = search_url(self.organization, keyword)
                events.append((EVENT_KEYWORD_MATCH, attrs))
        seen_meetings = set(state["meetings"])
        now = dt_util.utcnow()
        for meeting in meetings:
            if meeting.entity_id in seen_meetings or meeting.start < now:
                continue
            events.append(
                (
                    EVENT_MEETING_PUBLISHED,
                    {
                        "title": meeting.kind,
                        "start": meeting.start.isoformat(),
                        "url": meeting.url,
                        "organization": self.config_entry.title,
                    },
                )
            )
        return events

    async def _save_state(
        self,
        state: dict[str, Any],
        meetings: list[Meeting],
        per_keyword: dict[str, list[Document]],
    ) -> None:
        def merge(old: list[str], new: list[str]) -> list[str]:
            known = set(old)
            merged = old + [i for i in new if i not in known]
            return merged[-MAX_SEEN:]

        state["matches"] = merge(
            state["matches"],
            [d.entity_id for docs in per_keyword.values() for d in docs],
        )
        state["meetings"] = merge(state["meetings"], [m.entity_id for m in meetings])
        # A keyword that has never been read stays 'new', so it still starts
        # quietly once its search works.
        known = {k.lower() for k in state["keywords"]}
        state["keywords"] = [
            k
            for k in self.keywords
            if k not in self._keywords_unread or k.lower() in known
        ]
        state["baseline"] = True
        await self.store.async_save(state)
