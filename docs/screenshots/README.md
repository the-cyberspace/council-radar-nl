# README images

The images in `docs/images/` are made with `scripts/screenshots.py` (page helpers in `scripts/screenshots_page.js`)
from `docs/screenshots/shots.json`, in light and dark mode with the default theme, 1200 CSS pixels wide at device
scale factor 2.

1. Start a **throwaway** Home Assistant test instance with an empty configuration, finish onboarding in English,
   set the time zone to Europe/Amsterdam and copy `custom_components/raadsradar` into it. Never use your own Home
   Assistant: the script overwrites the dashboard `readme-shots`.
2. Add Council Radar NL for the example municipality used in `shots.json` with a few keywords.
3. Run, with Playwright (Chromium) and Pillow installed:

   ```bash
   HA_URL=http://test-ha:8123 HA_TOKEN=<token of the test instance> python3 scripts/screenshots.py --forbid <file>
   ```

   `--forbid <file>` is a local file (not in the repository) with words that must never be visible on an image.
