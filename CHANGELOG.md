# Changelog

All notable changes to this project are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project follows
[Semantic Versioning](https://semver.org/).

## Unreleased

## 0.2.1 (2026-12-28)

- The integration now has categories (local services, news), so it is easier to find in Home Assistant. Nothing
  else changes.

## 0.2.0 (2026-12-27)

First public release.

### Added

- README: example of asking Assist when the council meets next and whether your keywords came up.

### Changed

- The repository is now called `council-radar-nl` and the integration shows as **Council Radar NL**. The
  domain stays `raadsradar`, so existing entries and entity IDs do not change.
- The source status now asks for the configured body only (`/api/status?source=`): about 1 kB instead of
  several hundred kB twice a day.

### Fixed

- A keyword search that the API refuses on its own (a busy or slow phrase search, `search_busy` or
  `search_timeout`) no longer makes every entity unavailable until the next update. That keyword keeps its
  last matches; the other entities update as usual. The number of failed keyword searches is in the
  diagnostics.
- A `503` with `Retry-After` is retried once, like a `429`.
- A keyword whose search has never succeeded still starts quietly once it works, so existing documents do not
  fire events.

## 0.1.0 (2026-12-19)

### Added

- First version: pick a municipality, province or water board from OpenBesluitvorming.
- Calendar with its meetings (agenda of the next meeting in the description).
- Sensors: next meeting, recent documents, keyword matches, source status.
- Event entity: `keyword_match` for new documents with one of your keywords and
  `meeting_published` for newly scheduled meetings.
- Options: keywords, update interval, look-ahead and period for documents.
- Dutch and English translations, diagnostics.
