# Council Radar NL

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/raadsradar/brand/dark_icon.png">
  <img src="custom_components/raadsradar/brand/icon.png" alt="Council Radar NL icon: a town hall with a notification dot" width="96">
</picture>

[![Marketplace: available](https://img.shields.io/badge/Marketplace-available-41BDF5)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=the-cyberspace&repository=council-radar-nl&category=integration)
[![Latest release](https://img.shields.io/github/v/release/the-cyberspace/council-radar-nl?label=release)](https://github.com/the-cyberspace/council-radar-nl/releases/latest)
[![Minimum Home Assistant version (from hacs.json)](https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fraw.githubusercontent.com%2Fthe-cyberspace%2Fcouncil-radar-nl%2Fmain%2Fhacs.json&query=%24.homeassistant&label=Home%20Assistant&prefix=%E2%89%A5%20&color=41BDF5&logo=homeassistant&logoColor=white)](https://github.com/the-cyberspace/council-radar-nl/blob/main/hacs.json)
[![Validate workflow status](https://img.shields.io/github/actions/workflow/status/the-cyberspace/council-radar-nl/validate.yml?branch=main&label=validate)](https://github.com/the-cyberspace/council-radar-nl/actions/workflows/validate.yml)
[![Licence](https://img.shields.io/github/license/the-cyberspace/council-radar-nl?label=licence)](https://github.com/the-cyberspace/council-radar-nl/blob/main/LICENSE)

[![GitHub stars](https://img.shields.io/github/stars/the-cyberspace/council-radar-nl?style=flat&label=stars)](https://github.com/the-cyberspace/council-radar-nl/stargazers)
[![Downloads of all releases](https://img.shields.io/github/downloads/the-cyberspace/council-radar-nl/total?label=downloads)](https://github.com/the-cyberspace/council-radar-nl/releases)
[![Last commit](https://img.shields.io/github/last-commit/the-cyberspace/council-radar-nl?label=last%20commit)](https://github.com/the-cyberspace/council-radar-nl/commits/main)
[![Open issues](https://img.shields.io/github/issues/the-cyberspace/council-radar-nl?label=open%20issues)](https://github.com/the-cyberspace/council-radar-nl/issues)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/dashboard-dark.png">
  <img alt="A Home Assistant dashboard with built-in cards: the next council meeting of an example municipality, the number of recent documents and keyword matches, the source status, and the latest documents that match the keywords" src="docs/images/dashboard-light.png">
</picture>

*Example dashboard with the built-in tile, entities and calendar cards, in a clean test installation. The data is
the live public data of an example municipality.*

**See it in action.** Screenshots from a clean Home Assistant 2026.12 test instance: the setup dialog and the
integration page.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/setup-dark.png">
  <img alt="The Council Radar NL setup dialog: choose a municipality, province or water board and optional keywords" src="docs/images/setup-light.png" width="270">
</picture>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/integration-page-dark.png">
  <img alt="The Council Radar NL integration page in Home Assistant with its icon and one entry for an example municipality" src="docs/images/integration-page-light.png" width="560">
</picture>

**Know what your council decides, before it decides.** Council Radar NL brings the public decision-making of a Dutch
municipality, province or water board into Home Assistant: the meetings as a calendar with the agenda, the newest
council documents, and an event as soon as a document mentions one of *your* keywords (your street, a planned solar
park, "social housing"). It covers the 300+ public bodies that
[OpenBesluitvorming](https://openbesluitvorming.nl/) indexes, the successor of Open Raadsinformatie. No account and
no key are needed.

Council Radar NL is an independent project and is not affiliated with OpenBesluitvorming, Open State Foundation, VNG or
any public body.

## Installation

[![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=the-cyberspace&repository=council-radar-nl&category=integration)
[![Open your Home Assistant instance and start setting up this integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=raadsradar)

### Home Assistant Marketplace

1. Open **Settings → Marketplace**, search for **Council Radar NL** and open it. The first time you open the
   Marketplace, it asks you to confirm that you understand the risks of community content.
2. Install **Council Radar NL** and restart Home Assistant.
3. Add it: **Settings → Devices & services → Add integration → Council Radar NL**.

### Manual

Copy `custom_components/raadsradar` into the `custom_components` folder of your configuration and restart Home
Assistant.

## What you can do with it

- See every council, committee and board meeting in the Home Assistant calendar, with the agenda in the description.
- Get a phone notification when a new council document mentions your street, neighbourhood or a topic you follow.
- Show the next meeting and its agenda on your dashboard, or announce it in a morning briefing.
- Follow several bodies at once: your municipality, your province and your water board (one entry each).

## What you get

One service device per public body, with:

| Entity | What it shows |
|---|---|
| `calendar.<body>_meetings` | Meetings from 60 days ago up to the look-ahead window (default 60 days). The agenda of the next eight meetings is in the description, with a link to the meeting on the body's own portal. Meetings have only a start time; they are shown as two-hour blocks. |
| `sensor.<body>_next_meeting` | Start of the next meeting (timestamp). Attributes: `title`, `agenda` (up to 25 items), `url`, `upcoming`. |
| `sensor.<body>_recent_documents` | Number of documents for meetings in the period (default the last 14 days up to the look-ahead). Attribute `latest`: the ten newest with title, date and link. |
| `sensor.<body>_keyword_matches` | Only with keywords: documents and motions in the period that match a keyword. Attributes `per_keyword` and `latest` (with a short excerpt). |
| `sensor.<body>_source_status` | Diagnostic: whether OpenBesluitvorming's import of this body is up to date (`ok`, `stale`, `failing`, ...). |
| `event.<body>_new_item` | Fires `keyword_match` for every new match and `meeting_published` for every newly scheduled meeting. Attributes: title, date or start, link, keyword, excerpt and the body. |

### Example automation

```yaml
automation:
  - alias: "Council document about my street"
    triggers:
      - trigger: state
        entity_id: event.gemeente_voorbeeldstad_new_item
    conditions:
      - condition: template
        value_template: "{{ trigger.to_state.attributes.event_type == 'keyword_match' }}"
    actions:
      - action: notify.mobile_app_phone
        data:
          title: "Council: {{ trigger.to_state.attributes.keyword }}"
          message: "{{ trigger.to_state.attributes.title }}"
          data:
            url: "{{ trigger.to_state.attributes.url }}"
```

### Example: ask Assist

An automation with a sentence trigger lets you ask Assist when the council meets next and whether your keywords came
up. It only reads the sensors above.

```yaml
automation:
  - alias: "Assist: council agenda"
    triggers:
      - trigger: conversation
        command:
          - "what is on the council agenda"
          - "when does the council meet [again]"
    actions:
      - set_conversation_response: >
          {% set next = states('sensor.gemeente_voorbeeldstad_next_meeting') | as_datetime(none) %}
          {% set hits = states('sensor.gemeente_voorbeeldstad_keyword_matches') | int(0) %}
          {% if next is none %}I don't know when the council meets next.
          {% else %}The next meeting is {{ state_attr('sensor.gemeente_voorbeeldstad_next_meeting', 'title') }}
          on {{ as_local(next).strftime('%A %-d %B at %H:%M') }}.{% endif %}
          {% if hits > 0 %}Your keywords came up {{ hits }} times, for example in
          {{ (state_attr('sensor.gemeente_voorbeeldstad_keyword_matches', 'latest') | first).title }}.
          {% else %}Your keywords did not come up.{% endif %}
```

## Setup

Pick the municipality, province or water board from the list and, optionally, enter keywords. Later, under
**Configure**, you can change:

| Option | Default | Meaning |
|---|---|---|
| Keywords | – | Separated by commas or new lines, at most 10. `"social housing"` in quotes is searched as a phrase. A newly added keyword starts quietly: matches that already exist do not fire an event. |
| Update interval | 60 min | 30–360 minutes. |
| Meetings ahead | 60 days | How far ahead meetings are read. |
| Documents and matches from the last | 14 days | Period for recent documents and keyword matches. |

## How the data is updated

Every update runs one search for meetings, one for documents and one per keyword; the details of the next meetings
are read once and refreshed every six updates. The import status of the body is read every 12 hours. When the search for one keyword fails (the API can refuse a
busy phrase search on its own), that keyword keeps its last matches and the rest updates as usual. With the
default settings and three keywords that is about five requests an hour, far below the API's limit of 60 requests per
minute. A 429 answer is respected (`Retry-After`). The first update after setting up is a silent baseline: only new
items after that fire events.

OpenBesluitvorming itself imports from the bodies' council information systems (Notubiz, iBabs, GemeenteOplossingen,
Parlaeus) once a day; a new document can therefore take up to a day to appear.

## Privacy and data use

- Requests go only to `openbesluitvorming.nl` and carry the User-Agent
  `raadsradar-home-assistant/<version> (+https://github.com/the-cyberspace/council-radar-nl)`, as the API asks. No account, no key, no
  telemetry.
- Your keywords are sent to the search API as search terms. Do not use keywords you want to keep private (your
  own name, for example).
- The list of seen ids in `.storage` is removed with the entry. Diagnostics show how many keywords there are, not
  which.
- Document links point to OpenBesluitvorming's stored copy; it is only fetched when you open it.

## Data sources and attribution

- Meetings, agendas, documents and motions: [OpenBesluitvorming](https://openbesluitvorming.nl/) (API documentation
  at <https://openbesluitvorming.nl/docs/api>). The catalogue publishes the datasets under
  [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/deed.nl). The documents themselves are published by
  the public bodies; the body's own portal remains the authoritative source.
- OpenBesluitvorming is not an official publication and has no legal force; for permits and decisions with legal
  effect see the official publications (officielebekendmakingen.nl).

## Known limitations

- Some council systems (Notubiz) only give a generic title such as "Vergadering 2027-01-04 19:00:00". For the next
  eight meetings Council Radar NL takes the name from the portal link when there is one; further ahead they stay
  "Vergadering".
- The date of a document is the date of the meeting where it was (last) discussed, not the publication date.
- Search finds whole words; `zon` does not match `zonnepark`.
- When OpenBesluitvorming's import of a body fails, nothing new arrives: watch the *Source status* sensor.
- About sixty bodies are listed but not (yet) imported, for example because the body has not approved it.

## Troubleshooting

- **"Could not reach OpenBesluitvorming"**: the service is down or blocked by your network. Try again later.
- **No new documents for days**: check *Source status*; `failing` means the import at OpenBesluitvorming
  has a problem, not your installation. See <https://openbesluitvorming.nl/api/status>.
- **No events**: the first update is a silent baseline, and a newly added keyword starts quietly too.
- Diagnostics: **Settings → Devices & services → Council Radar NL → ⋮ → Download diagnostics**.

## Removal

Settings → Devices & services → Council Radar NL → ⋮ → **Delete**. This also removes the stored list of seen items.
Then uninstall it in the Marketplace (or delete `custom_components/raadsradar`) and restart Home Assistant.

## Languages

The setup, options, entity names and states are available in **English** and **Dutch (Nederlands)**. Home
Assistant picks the language of your user profile; other languages fall back to English. Translations are welcome:
copy `custom_components/raadsradar/translations/en.json` to `<language code>.json` and open a pull request.

### Nederlands

Council Radar NL haalt de openbare besluitvorming van een Nederlandse gemeente, provincie of waterschap naar Home
Assistant: alle vergaderingen als agenda (met de agendapunten), de nieuwste raadsstukken en een gebeurtenis zodra
een stuk een van *jouw* trefwoorden noemt, zoals je straat, een gepland zonnepark of "sociale huurwoningen". De
gegevens komen van [OpenBesluitvorming](https://openbesluitvorming.nl/), de opvolger van Open Raadsinformatie, en
zijn vrij te gebruiken (CC0). Geen account of sleutel nodig. Installeren via **Instellingen → Marketplace** (of
handmatig), daarna **Instellingen → Apparaten & diensten → Integratie toevoegen → Council Radar NL**. Alle schermen zijn
in het Nederlands vertaald.

## Development

```bash
python3.14 -m venv .venv && .venv/bin/pip install -r requirements_test.txt
.venv/bin/pytest --cov
```

The tests use a made-up municipality (no network). CI runs hassfest, the Marketplace validation action
(`hacs/action`), ruff, mypy `--strict` and pytest (coverage at least 95 %).

## Support this project

⭐ If this project is useful to you, please give it a star on GitHub. It helps other Home Assistant users find it,
and it keeps me motivated to keep improving it. Bug reports, ideas and pull requests are just as welcome: open an
issue or a discussion.

## Contributing

New ideas and extensions are always welcome. Open a
[feature request](https://github.com/the-cyberspace/council-radar-nl/issues/new?template=feature_request.yml) and describe what you would like to see.

## Licence

MIT, see [LICENSE](LICENSE). The data is not covered by this licence; see *Data sources and attribution*.
