"""Pure helpers: parse API results into small records (no Home Assistant)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
import html
import re
from typing import Any
from urllib.parse import unquote_plus, urlencode

from .api import entity_quote
from .const import API_BASE, MAX_KEYWORDS, MAX_SUMMARY, SITE_URL

_MEETING_TITLE = re.compile(
    r"^\s*vergadering\s*-\s*(?P<kind>.+?)\s*-\s*\d{4}-\d{2}-\d{2}T[\d:.]+Z?\s*$",
    re.IGNORECASE,
)
# Notubiz: "Vergadering 2027-01-04 19:00:00" (no kind at all).
_DATED_TITLE = re.compile(
    r"^\s*vergadering\s+\d{4}-\d{2}-\d{2}(?:[ T][\d:.]+Z?)?\s*$", re.IGNORECASE
)
# Notubiz portal links end in the meeting name: /vergadering/<id>/<name>
_NOTUBIZ_SLUG = re.compile(r"/vergadering/\d+/(?P<slug>[^/?#]+)")
GENERIC_KIND = "Vergadering"
_TAG = re.compile(r"<[^>]+>")
_SPACE = re.compile(r"\s+")


@dataclass
class Meeting:
    """One meeting."""

    entity_id: str
    title: str
    start: datetime
    kind: str
    url: str
    agenda: list[str] = field(default_factory=list)


@dataclass
class Document:
    """One document (or motion) hit."""

    entity_id: str
    title: str
    date: datetime | None
    url: str
    summary: str = ""
    keyword: str | None = None
    entity_type: str = "Document"

    def as_attr(self) -> dict[str, Any]:
        """Return a compact dict for state attributes and events."""
        data: dict[str, Any] = {
            "title": self.title,
            "date": self.date.isoformat() if self.date else None,
            "url": self.url,
            "type": self.entity_type,
        }
        if self.keyword:
            data["keyword"] = self.keyword
        if self.summary:
            data["summary"] = self.summary
        return data


def parse_time(value: Any) -> datetime | None:
    """Parse an API timestamp ('2026-12-17T18:30:00Z')."""
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def meeting_kind(title: str) -> str:
    """Return the kind of meeting from its title, in sentence case."""
    if _DATED_TITLE.match(title or ""):
        return GENERIC_KIND
    match = _MEETING_TITLE.match(title or "")
    kind = match.group("kind") if match else (title or "").strip()
    kind = _SPACE.sub(" ", kind)
    if not kind:
        return GENERIC_KIND
    return kind[0].upper() + kind[1:]


def plain(text: Any, limit: int = MAX_SUMMARY) -> str:
    """Strip tags and entities, collapse whitespace, cut to a limit."""
    if not isinstance(text, str):
        return ""
    out = _SPACE.sub(" ", html.unescape(_TAG.sub("", text))).strip()
    if len(out) > limit:
        out = out[: limit - 1].rstrip() + "…"
    return out


def kind_from_source_url(url: Any) -> str | None:
    """Return the meeting name from a Notubiz portal link, if it has one."""
    if not isinstance(url, str):
        return None
    match = _NOTUBIZ_SLUG.search(url)
    if not match:
        return None
    name = _SPACE.sub(" ", unquote_plus(match.group("slug"))).strip()
    return name[0].upper() + name[1:] if name else None


def search_url(organization: str, query: str = "", entity_type: str = "") -> str:
    """Return a link to the public search page."""
    params = {"organization": organization}
    if query:
        params["query"] = query
    if entity_type:
        params["entityType"] = entity_type
    return f"{SITE_URL}?{urlencode(params)}"


def document_url(entity_id: str, download_url: Any) -> str:
    """Return the stored copy of a document, else the source file."""
    if entity_id.startswith("document:"):
        return f"{API_BASE}/api/entities/{entity_quote(entity_id)}/pdf"
    return download_url if isinstance(download_url, str) else ""


def parse_meeting(raw: dict[str, Any], organization: str) -> Meeting | None:
    """Parse a meeting search result."""
    start = parse_time(raw.get("sortDate"))
    entity_id = raw.get("entityId")
    if start is None or not isinstance(entity_id, str):
        return None
    title = str(raw.get("title") or "")
    return Meeting(
        entity_id=entity_id,
        title=title,
        start=start,
        kind=meeting_kind(title),
        url=search_url(organization, entity_type="Meeting"),
    )


def parse_document(
    raw: dict[str, Any], organization: str, keyword: str | None = None
) -> Document | None:
    """Parse a document or motion search result."""
    entity_id = raw.get("entityId")
    if not isinstance(entity_id, str):
        return None
    url = document_url(entity_id, raw.get("downloadUrl")) or search_url(
        organization, keyword or ""
    )
    return Document(
        entity_id=entity_id,
        title=plain(raw.get("title"), 160) or "Document",
        date=parse_time(raw.get("sortDate")),
        url=url,
        summary=plain(raw.get("summaryHtml") or raw.get("summary")),
        keyword=keyword,
        entity_type=str(raw.get("entityType") or "Document"),
    )


def agenda_titles(detail: dict[str, Any], limit: int) -> list[str]:
    """Return the agenda item titles of a meeting detail, numbered."""
    items = detail.get("agenda")
    if not isinstance(items, list):
        return []
    ordered = sorted(
        (i for i in items if isinstance(i, dict) and i.get("title")),
        key=lambda i: (i.get("order") is None, i.get("order") or 0),
    )
    out = []
    for item in ordered[:limit]:
        number = str(item.get("number") or "").strip()
        title = plain(item.get("title"), 140)
        out.append(f"{number}. {title}" if number else title)
    return out


def parse_keywords(text: str | None) -> list[str]:
    """Split the keyword option into terms.

    Commas or new lines separate terms. Quotes are kept, so a phrase is searched
    as a phrase. Duplicates (case-insensitive) are dropped; at most MAX_KEYWORDS.
    """
    out: list[str] = []
    seen: set[str] = set()
    for part in re.split(r"[,\n;]", text or ""):
        term = _SPACE.sub(" ", part).strip()
        if not term or term.strip('"') == "":
            continue
        if term.lower() in seen:
            continue
        seen.add(term.lower())
        out.append(term)
    return out[:MAX_KEYWORDS]
