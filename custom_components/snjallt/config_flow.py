"""Config flow: discovered over zeroconf, or typed in. No token, no pairing (ADR 016)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import SnjalltApi, SnjalltError, SnjalltRejected
from .const import (
    CONF_SHOW_DASHBOARD,
    DEFAULT_PORT,
    DEFAULT_SHOW_DASHBOARD,
    DEFAULT_TITLE,
    DOMAIN,
    MANUFACTURER,
)

DASHBOARD_FIELD = {vol.Required(CONF_SHOW_DASHBOARD, default=DEFAULT_SHOW_DASHBOARD): bool}


def _title(identity: dict[str, Any]) -> str:
    """The entry title: the hot tub's installer name, else the brand."""
    return (identity.get("tubNames") or {}).get("hot") or DEFAULT_TITLE


class SnjalltConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return SnjalltOptionsFlow(config_entry)

    def __init__(self) -> None:
        self._host: str | None = None
        self._port: int = DEFAULT_PORT
        self._name: str = DEFAULT_TITLE

    async def _identify(self, host: str, port: int) -> dict[str, Any]:
        return await SnjalltApi(async_get_clientsession(self.hass), host, port).identity()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input.get(CONF_PORT, DEFAULT_PORT)
            try:
                identity = await self._identify(host, port)
            except SnjalltRejected as err:
                # 403 is the display's Host check: a router DNS name (pottur.lan) is refused.
                errors["base"] = "host_refused" if err.status == 403 else "not_a_display"
            except SnjalltError:
                errors["base"] = "cannot_connect"
            else:
                if identity.get("vendor") != "snjallt" or not identity.get("deviceId"):
                    errors["base"] = "not_a_display"
                else:
                    await self.async_set_unique_id(identity["deviceId"])
                    self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_PORT: port})
                    return self.async_create_entry(
                        title=_title(identity),
                        data={CONF_HOST: host, CONF_PORT: port},
                        options={
                            CONF_SHOW_DASHBOARD: user_input.get(
                                CONF_SHOW_DASHBOARD, DEFAULT_SHOW_DASHBOARD
                            )
                        },
                    )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_HOST, default="pottur.local"): str,
                    vol.Optional(CONF_PORT, default=DEFAULT_PORT): int,
                    **DASHBOARD_FIELD,
                }
            ),
            errors=errors,
        )

    async def async_step_zeroconf(self, discovery_info: ZeroconfServiceInfo) -> ConfigFlowResult:
        if discovery_info.properties.get("vendor") != "snjallt":
            return self.async_abort(reason="not_a_display")
        # The IP, not the advertised .local name: HA's resolver may not do mDNS for aiohttp.
        host = str(discovery_info.ip_address)
        port = discovery_info.port or DEFAULT_PORT
        try:
            identity = await self._identify(host, port)
        except SnjalltError:
            return self.async_abort(reason="cannot_connect")
        # The advert is only a hint; the display's own answer must say it is one, as in the user step.
        if identity.get("vendor") != "snjallt" or not identity.get("deviceId"):
            return self.async_abort(reason="not_a_display")
        await self.async_set_unique_id(identity["deviceId"])
        # A known display that moved (DHCP) just gets its address updated and reloaded.
        self._abort_if_unique_id_configured(updates={CONF_HOST: host, CONF_PORT: port})
        self._host, self._port = host, port
        self._name = _title(identity)
        self.context["title_placeholders"] = {"name": self._name, "manufacturer": MANUFACTURER}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title=self._name,
                data={CONF_HOST: self._host, CONF_PORT: self._port},
                options={
                    CONF_SHOW_DASHBOARD: user_input.get(CONF_SHOW_DASHBOARD, DEFAULT_SHOW_DASHBOARD)
                },
            )
        return self.async_show_form(
            step_id="zeroconf_confirm",
            data_schema=vol.Schema(DASHBOARD_FIELD),
            description_placeholders={"name": self._name, "host": self._host or ""},
        )


class SnjalltOptionsFlow(OptionsFlow):
    """Settings that can change after setup: whether the dashboard is in the sidebar."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={**self._entry.options, **user_input})
        current = self._entry.options.get(CONF_SHOW_DASHBOARD, DEFAULT_SHOW_DASHBOARD)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({vol.Required(CONF_SHOW_DASHBOARD, default=current): bool}),
        )
