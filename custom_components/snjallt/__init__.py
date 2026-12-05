"""The Snjallt.is integration: a Snjallt hot tub display on the local network.

Home Assistant gets what a phone on the Wi-Fi gets, through the same endpoints, and acts only
through the display's state machine. It never talks to the Shellys (ADR 016).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import SnjalltApi, SnjalltError
from .const import CONF_SHOW_DASHBOARD, DEFAULT_PORT, DEFAULT_SHOW_DASHBOARD, DOMAIN, TUBS
from .coordinator import TubCoordinator
from .dashboard import async_register_dashboard, async_unregister_dashboard

PLATFORMS = [Platform.SENSOR, Platform.BINARY_SENSOR, Platform.NUMBER, Platform.BUTTON]


@dataclass
class SnjalltData:
    api: SnjalltApi
    identity: dict[str, Any]
    tubs: dict[str, TubCoordinator]


type SnjalltConfigEntry = ConfigEntry[SnjalltData]


async def async_setup_entry(hass: HomeAssistant, entry: SnjalltConfigEntry) -> bool:
    api = SnjalltApi(
        async_get_clientsession(hass), entry.data[CONF_HOST], entry.data.get(CONF_PORT, DEFAULT_PORT)
    )
    try:
        identity = await api.identity()
    except SnjalltError as err:
        raise ConfigEntryNotReady(f"Display not reachable at {api.base_url}: {err}") from err

    # The address may have moved to a different device since the entry was made (DHCP).
    # Never drive a tub that is not the one the user added.
    if entry.unique_id and identity.get("deviceId") != entry.unique_id:
        raise ConfigEntryNotReady(
            f"{api.base_url} is now display {identity.get('deviceId')}, not {entry.unique_id}"
        )

    tubs: dict[str, TubCoordinator] = {}
    for tub in TUBS:
        if tub not in (identity.get("tubs") or ["hot"]):
            continue
        coordinator = TubCoordinator(hass, api, tub)
        await coordinator.async_config_entry_first_refresh()
        tubs[tub] = coordinator

    entry.runtime_data = SnjalltData(api=api, identity=identity, tubs=tubs)

    for coordinator in tubs.values():
        entry.async_create_background_task(
            hass, coordinator.async_run_stream(), f"snjallt stream {coordinator.tub}"
        )
        entry.async_on_unload(coordinator.stop_stream)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_update_dashboard(hass, joining=entry.entry_id)
    # Changing the options (e.g. the dashboard) reloads the entry, which re-applies them.
    entry.async_on_unload(entry.add_update_listener(_async_options_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: SnjalltConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        _async_update_dashboard(hass, leaving=entry.entry_id)
    return unloaded


async def _async_options_updated(hass: HomeAssistant, entry: SnjalltConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


def _async_update_dashboard(
    hass: HomeAssistant, joining: str | None = None, leaving: str | None = None
) -> None:
    """The tub dashboard is in the sidebar while any loaded display has it turned on.

    `joining` is the entry being set up right now (not LOADED yet), `leaving` the one unloading.
    """
    wanted = any(
        other.entry_id != leaving
        and (other.entry_id == joining or other.state is ConfigEntryState.LOADED)
        and other.options.get(CONF_SHOW_DASHBOARD, DEFAULT_SHOW_DASHBOARD)
        for other in hass.config_entries.async_entries(DOMAIN)
    )
    if wanted:
        async_register_dashboard(hass)
    else:
        async_unregister_dashboard(hass)
