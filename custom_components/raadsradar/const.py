"""Constants for Council Radar NL."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "raadsradar"

API_BASE: Final = "https://openbesluitvorming.nl"
SITE_URL: Final = "https://openbesluitvorming.nl/"
USER_AGENT_NAME: Final = "raadsradar-home-assistant"
PROJECT_URL: Final = "https://github.com/the-cyberspace/council-radar-nl"

CONF_ORGANIZATION: Final = "organization"
CONF_KEYWORDS: Final = "keywords"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_LOOKAHEAD_DAYS: Final = "lookahead_days"
CONF_DOCUMENT_DAYS: Final = "document_days"

DEFAULT_SCAN_INTERVAL: Final = 60  # minutes
MIN_SCAN_INTERVAL: Final = 30
MAX_SCAN_INTERVAL: Final = 360
DEFAULT_LOOKAHEAD_DAYS: Final = 60
MIN_LOOKAHEAD_DAYS: Final = 7
MAX_LOOKAHEAD_DAYS: Final = 180
DEFAULT_DOCUMENT_DAYS: Final = 14
MIN_DOCUMENT_DAYS: Final = 1
MAX_DOCUMENT_DAYS: Final = 60

# Past meetings stay in the calendar for this many days.
PAST_DAYS: Final = 60
MAX_KEYWORDS: Final = 10
# Lists in state attributes stay small (recorder limit 16 KB per state).
MAX_LIST_ATTR: Final = 10
MAX_AGENDA_ITEMS: Final = 25
MAX_SUMMARY: Final = 200
# Seen ids kept to recognise new matches and meetings.
MAX_SEEN: Final = 2000
# The source status answer is large (one row per organisation); read it rarely.
STATUS_INTERVAL_HOURS: Final = 12

STORAGE_VERSION: Final = 1

EVENT_KEYWORD_MATCH: Final = "keyword_match"
EVENT_MEETING_PUBLISHED: Final = "meeting_published"
EVENT_TYPES: Final = (EVENT_KEYWORD_MATCH, EVENT_MEETING_PUBLISHED)

SOURCE_STATES: Final = (
    "ok",
    "stale",
    "failing",
    "never_imported",
    "not_implemented",
    "discontinued",
)
ORGANIZATION_TYPES: Final = ("gemeente", "provincie", "waterschap")
