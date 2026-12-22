"""Config flow for Council Radar NL."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
)
import probatio as vol

from . import async_user_agent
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
    MAX_DOCUMENT_DAYS,
    MAX_LOOKAHEAD_DAYS,
    MAX_SCAN_INTERVAL,
    MIN_DOCUMENT_DAYS,
    MIN_LOOKAHEAD_DAYS,
    MIN_SCAN_INTERVAL,
    ORGANIZATION_TYPES,
)
from .model import parse_keywords


def source_title(source: dict[str, Any]) -> str:
    """Return the entry title, e.g. 'Gemeente Voorbeeldstad'."""
    kind = str(source.get("organizationType") or "")
    label = str(source.get("label") or source.get("key"))
    if kind in ORGANIZATION_TYPES and not label.lower().startswith(kind):
        return f"{kind.capitalize()} {label}"
    return label


def _number(minimum: int, maximum: int, unit: str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=minimum,
            max=maximum,
            step=1,
            mode=NumberSelectorMode.BOX,
            unit_of_measurement=unit,
        )
    )


class RaadsradarConfigFlow(ConfigFlow, domain=DOMAIN):
    """Choose one municipality, province or water board."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialise the flow."""
        self._sources: dict[str, dict[str, Any]] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> RaadsradarOptionsFlow:
        """Return the options flow."""
        return RaadsradarOptionsFlow()

    async def _client(self) -> OpenBesluitvormingClient:
        return OpenBesluitvormingClient(
            async_get_clientsession(self.hass), await async_user_agent(self.hass)
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Pick the organisation."""
        errors: dict[str, str] = {}
        client = await self._client()
        if not self._sources:
            try:
                sources = await client.sources()
            except ApiError:
                return self.async_abort(reason="cannot_connect")
            self._sources = {
                s["key"]: s
                for s in sources
                if s.get("organizationType") in ORGANIZATION_TYPES
            }
            if not self._sources:
                return self.async_abort(reason="cannot_connect")

        if user_input is not None:
            # The selector only offers known keys.
            key = user_input[CONF_ORGANIZATION]
            await self.async_set_unique_id(key)
            self._abort_if_unique_id_configured()
            try:
                await client.search(organization=key, limit=1)
            except ApiError:
                errors["base"] = "cannot_connect"
            else:
                keywords = ", ".join(parse_keywords(user_input.get(CONF_KEYWORDS)))
                return self.async_create_entry(
                    title=source_title(self._sources[key]),
                    data={CONF_ORGANIZATION: key},
                    options={
                        CONF_KEYWORDS: keywords,
                        CONF_SCAN_INTERVAL: DEFAULT_SCAN_INTERVAL,
                        CONF_LOOKAHEAD_DAYS: DEFAULT_LOOKAHEAD_DAYS,
                        CONF_DOCUMENT_DAYS: DEFAULT_DOCUMENT_DAYS,
                    },
                )

        options = [
            SelectOptionDict(value=key, label=source_title(s))
            for key, s in sorted(
                self._sources.items(), key=lambda kv: source_title(kv[1]).lower()
            )
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_ORGANIZATION): SelectSelector(
                    SelectSelectorConfig(
                        options=options, mode=SelectSelectorMode.DROPDOWN
                    )
                ),
                vol.Optional(CONF_KEYWORDS, default=""): TextSelector(
                    TextSelectorConfig(multiline=True)
                ),
            }
        )
        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
            description_placeholders={"count": str(len(self._sources))},
        )


class RaadsradarOptionsFlow(OptionsFlow):
    """Keywords and timing."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Show the options."""
        if user_input is not None:
            data = {
                CONF_KEYWORDS: ", ".join(parse_keywords(user_input.get(CONF_KEYWORDS))),
                CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                CONF_LOOKAHEAD_DAYS: int(user_input[CONF_LOOKAHEAD_DAYS]),
                CONF_DOCUMENT_DAYS: int(user_input[CONF_DOCUMENT_DAYS]),
            }
            return self.async_create_entry(data=data)
        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_KEYWORDS, default=opts.get(CONF_KEYWORDS, "")
                ): TextSelector(TextSelectorConfig(multiline=True)),
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): _number(MIN_SCAN_INTERVAL, MAX_SCAN_INTERVAL, "min"),
                vol.Required(
                    CONF_LOOKAHEAD_DAYS,
                    default=opts.get(CONF_LOOKAHEAD_DAYS, DEFAULT_LOOKAHEAD_DAYS),
                ): _number(MIN_LOOKAHEAD_DAYS, MAX_LOOKAHEAD_DAYS, "d"),
                vol.Required(
                    CONF_DOCUMENT_DAYS,
                    default=opts.get(CONF_DOCUMENT_DAYS, DEFAULT_DOCUMENT_DAYS),
                ): _number(MIN_DOCUMENT_DAYS, MAX_DOCUMENT_DAYS, "d"),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
