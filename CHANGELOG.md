# Changelog

All notable changes to this project are documented in this file. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project follows
[Semantic Versioning](https://semver.org/).

## Unreleased

### Added

- README: example of asking Assist when the council meets next and whether your keywords came up.

### Changed

- The repository is now called `council-radar-nl` and the integration shows as **Council Radar NL**. The
  domain stays `raadsradar`, so existing entries and entity IDs do not change.

## 0.1.0 (2026-12-19)

### Added

- First version: pick a municipality, province or water board from OpenBesluitvorming.
- Calendar with its meetings (agenda of the next meeting in the description).
- Sensors: next meeting, recent documents, keyword matches, source status.
- Event entity: `keyword_match` for new documents with one of your keywords and
  `meeting_published` for newly scheduled meetings.
- Options: keywords, update interval, look-ahead and period for documents.
- Dutch and English translations, diagnostics.
