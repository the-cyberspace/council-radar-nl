"""Tests for the pure helpers."""

from __future__ import annotations

from custom_components.raadsradar.model import (
    agenda_titles,
    document_url,
    kind_from_source_url,
    meeting_kind,
    parse_document,
    parse_keywords,
    parse_meeting,
    parse_time,
    plain,
    search_url,
)


def test_meeting_kind() -> None:
    """Titles with a timestamp become the kind of meeting."""
    assert (
        meeting_kind("Vergadering - gemeenteraad - 2026-12-17T18:30:00Z")
        == "Gemeenteraad"
    )
    assert (
        meeting_kind("vergadering - college van b&w - 2026-12-01T08:30:00Z")
        == "College van b&w"
    )
    assert meeting_kind("Raadsvergadering 2024-11-07") == "Raadsvergadering 2024-11-07"
    assert meeting_kind("") == "Vergadering"
    assert meeting_kind("Vergadering 2027-01-04 19:00:00") == "Vergadering"


def test_kind_from_source_url() -> None:
    """The Notubiz portal link carries the meeting name."""
    assert (
        kind_from_source_url("https://x.example.org/vergadering/1/raad+in+gesprek")
        == "Raad in gesprek"
    )
    assert kind_from_source_url("https://x.example.org/Agenda/Index/abc") is None
    assert kind_from_source_url("https://x.example.org/vergadering/1/+") is None
    assert kind_from_source_url(None) is None


def test_plain_and_time() -> None:
    """Markup is removed and long text is cut."""
    assert plain("a <b>b</b> &amp;\n c") == "a b & c"
    assert plain("x" * 300, 10) == "x" * 9 + "…"
    assert plain(None) == ""
    assert parse_time("2026-12-17T18:30:00Z").isoformat() == "2026-12-17T18:30:00+00:00"
    assert parse_time("bogus") is None
    assert parse_time(None) is None


def test_keywords() -> None:
    """Commas and new lines split; duplicates and empty quotes go."""
    assert parse_keywords('zonnepark, Zonnepark\n"sociale huurwoningen"; ""; ,') == [
        "zonnepark",
        '"sociale huurwoningen"',
    ]
    assert len(parse_keywords(",".join(f"w{i}" for i in range(20)))) == 10
    assert parse_keywords(None) == []


def test_urls_and_parsing() -> None:
    """Documents link to the stored copy; meetings to the search page."""
    assert search_url("x", "a b", "Meeting") == (
        "https://openbesluitvorming.nl/?organization=x&query=a+b&entityType=Meeting"
    )
    assert document_url("document:a:b", None).endswith(
        "/api/entities/document%3Aa%3Ab/pdf"
    )
    assert (
        document_url("motion:a:b", "https://e.example.org/m.pdf")
        == "https://e.example.org/m.pdf"
    )
    assert document_url("motion:a:b", None) == ""
    assert parse_meeting({"entityId": "m:1"}, "x") is None
    assert parse_meeting({"sortDate": "2026-01-01T00:00:00Z"}, "x") is None
    doc = parse_document({"entityId": "motion:1", "entityType": "Motion"}, "x", "kw")
    assert doc is not None
    assert doc.title == "Document"
    assert doc.url == "https://openbesluitvorming.nl/?organization=x&query=kw"
    assert doc.as_attr() == {
        "title": "Document",
        "date": None,
        "url": doc.url,
        "type": "Motion",
        "keyword": "kw",
    }
    assert parse_document({}, "x") is None


def test_agenda() -> None:
    """Agenda items are ordered and numbered."""
    detail = {
        "agenda": [
            {"title": "B", "order": 2},
            {"title": "A", "order": 1, "number": "1"},
            {"title": "C"},
            "junk",
        ]
    }
    assert agenda_titles(detail, 10) == ["1. A", "B", "C"]
    assert agenda_titles(detail, 1) == ["1. A"]
    assert agenda_titles({}, 5) == []
