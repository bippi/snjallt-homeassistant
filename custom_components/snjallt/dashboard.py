"""A ready-made tub dashboard that appears in the sidebar by itself.

Installing the integration is all it takes: while a display is set up, "Hot tub" / "Pottur"
sits in the sidebar. The cards are built from the entity registry every time the dashboard
opens, so it follows the tubs whatever they are named, in whatever language Home Assistant
was in at setup, and it never writes to the user's own dashboards. Each user can hide it from
their sidebar like any other panel.

It registers the same way Home Assistant registers a YAML dashboard (a read-only config object
plus a Lovelace panel). That uses Lovelace's internals, so every step is guarded: if a future
Home Assistant changes them, the dashboard is skipped with a warning and the integration
keeps working.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from homeassistant.components import frontend
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

URL_PATH = "snjallt"
ICON = "mdi:hot-tub"

TEXT = {
    "en": {
        "title": "Hot tub",
        "actions": "Actions",
        "history": "Temperature history",
        "tub": "Tub",
        "flow": "Flow",
        "target": "Target",
        "confirm_fill": "Start filling the tub?",
        "confirm_drain": "Drain the tub? All the water will go.",
        "none": "No Snjallt.is tub found yet. The display may still be connecting.",
    },
    "is": {
        "title": "Pottur",
        "actions": "Aðgerðir",
        "history": "Hitasaga",
        "tub": "Pottur",
        "flow": "Flæði",
        "target": "Óskahiti",
        "confirm_fill": "Byrja að fylla pottinn?",
        "confirm_drain": "Tæma pottinn? Allt vatnið fer.",
        "none": "Enginn Snjallt.is pottur fannst enn. Skjárinn gæti enn verið að tengjast.",
    },
}


def _text(hass: HomeAssistant) -> dict[str, str]:
    return TEXT["is"] if (hass.config.language or "").lower().startswith("is") else TEXT["en"]


# ---------------------------------------------------------------------------- config builder


def find_tubs(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Every Snjallt.is tub device, hot before cold, with entity ids by translation key."""
    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    by_device: dict[str, dict[str, str]] = {}
    for entry in ent_reg.entities.values():
        if entry.platform != DOMAIN or not entry.device_id or not entry.translation_key:
            continue
        if entry.disabled_by is not None:
            continue
        by_device.setdefault(entry.device_id, {})[entry.translation_key] = entry.entity_id

    tubs = []
    for device_id, entities in by_device.items():
        device = dev_reg.async_get(device_id)
        if device is None:
            continue
        cold = any(str(ident).endswith("_cold") for _, ident in device.identifiers)
        tubs.append(
            {
                "name": device.name_by_user or device.name,
                "cold": cold,
                "entities": entities,
            }
        )
    tubs.sort(key=lambda t: (t["cold"], t["name"] or ""))
    return tubs


def _short_names(hass: HomeAssistant, tub: dict[str, Any]) -> dict[str, str]:
    """Entity names without the tub's name in front ("Pottahiti", not "Heitur pottur Pottahiti").

    The heading already says which tub it is, and the long names get cut off on a phone.
    """
    prefix = f"{tub['name']} " if tub["name"] else ""
    names = {}
    for key, entity_id in tub["entities"].items():
        state = hass.states.get(entity_id)
        name = state.attributes.get("friendly_name") if state else None
        if name and prefix and name.startswith(prefix):
            names[key] = name[len(prefix):]
    return names


def _only_if_offered(entity_id: str) -> list[dict[str, Any]]:
    # A button is unavailable when the display does not offer that action right now.
    return [{"condition": "state", "entity": entity_id, "state_not": "unavailable"}]


def _action_tile(
    entity_id: str, name: str | None, icon: str, color: str, confirm: str | None = None
) -> dict:
    tap: dict[str, Any] = {
        "action": "perform-action",
        "perform_action": "button.press",
        "target": {"entity_id": entity_id},
    }
    if confirm:
        tap["confirmation"] = {"text": confirm}
    card = {
        "type": "tile",
        "entity": entity_id,
        "icon": icon,
        "color": color,
        "vertical": True,
        # A button's state is only when it was last pressed: not worth showing.
        "hide_state": True,
        "grid_options": {"columns": 4, "rows": 2},
        "tap_action": tap,
        "visibility": _only_if_offered(entity_id),
    }
    if name:
        card["name"] = name
    return card


def _named(card: dict[str, Any], names: dict[str, str], key: str) -> dict[str, Any]:
    if key in names:
        card["name"] = names[key]
    return card


def tub_sections(
    tub: dict[str, Any], t: dict[str, str], names: dict[str, str] | None = None
) -> list[dict[str, Any]]:
    """The sections for one tub."""
    e = tub["entities"]
    n = names or {}
    status: list[dict[str, Any]] = [
        {
            "type": "heading",
            "heading": tub["name"] or t["title"],
            "icon": ICON,
            "badges": [
                {"type": "entity", "entity": e[key], "show_state": True, "color": color}
                for key, color in (("reachable", "green"), ("flow", "blue"))
                if key in e
            ],
        }
    ]

    if "phase" in e:
        status.append(
            {
                "type": "markdown",
                "text_only": True,
                "content": (
                    f"{{% set s = {json.dumps(e['phase'])} %}}"
                    "## {{ state_attr(s, 'label') or states(s) }}\n\n"
                    "{{ state_attr(s, 'detail') or '' }}\n\n"
                    "{% if state_attr(s, 'last_error') %}"
                    "⚠️ **{{ state_attr(s, 'last_error') }}**{% endif %}"
                ),
            }
        )

    half = {"columns": 6}
    if "pot_temperature" in e:
        status.append(_named({"type": "tile", "entity": e["pot_temperature"],
                              "icon": "mdi:thermometer-water", "color": "red",
                              "grid_options": half}, n, "pot_temperature"))
    if "flow_temperature" in e:
        status.append(_named({"type": "tile", "entity": e["flow_temperature"],
                              "icon": "mdi:waves-arrow-right", "color": "orange",
                              "grid_options": half}, n, "flow_temperature"))
    if "target" in e:
        status.append(
            _named(
                {
                    "type": "tile",
                    "entity": e["target"],
                    "icon": "mdi:thermostat",
                    "color": "deep-orange",
                    "features_position": "inline",
                    "features": [{"type": "numeric-input", "style": "buttons"}],
                },
                n,
                "target",
            )
        )
    if "last_fill_completed" in e:
        status.append(_named({"type": "tile", "entity": e["last_fill_completed"],
                              "icon": "mdi:calendar-check", "grid_options": half},
                             n, "last_fill_completed"))
    if "fill_started" in e:
        card: dict[str, Any] = _named({"type": "tile", "entity": e["fill_started"],
                                       "icon": "mdi:timer-sand", "grid_options": half},
                                      n, "fill_started")
        if "flow" in e:
            card["visibility"] = [{"condition": "state", "entity": e["flow"], "state": "on"}]
        status.append(card)

    buttons = [
        _action_tile(e[key], n.get(key), icon, color, t.get(confirm) if confirm else None)
        for key, icon, color, confirm in (
            ("fylla", "mdi:water-plus", "blue", "confirm_fill"),
            ("taema", "mdi:water-minus", "brown", "confirm_drain"),
            ("stop", "mdi:stop-circle", "red", None),
            ("hita_nuna", "mdi:fire", "deep-orange", None),
            ("hita_nuna_cancel", "mdi:fire-off", "grey", None),
            ("acknowledge", "mdi:check-circle", "green", None),
        )
        if key in e
    ]

    temps = [
        {"entity": e[key], "name": t[name]}
        for key, name in (("pot_temperature", "tub"), ("flow_temperature", "flow"), ("target", "target"))
        if key in e
    ]
    activity = [_named({"entity": e[key]}, n, key) for key in ("flow", "phase") if key in e]

    sections: list[dict[str, Any]] = [{"type": "grid", "cards": status}]
    if buttons:
        sections.append(
            {
                "type": "grid",
                "cards": [
                    {"type": "heading", "heading": t["actions"], "heading_style": "subtitle"},
                    *buttons,
                ],
            }
        )
    history: list[dict[str, Any]] = []
    for entities in (temps, activity):
        if entities:
            history.append({"type": "history-graph", "hours_to_show": 24,
                            "grid_options": {"columns": "full"}, "entities": entities})
    if history:
        sections.append(
            {
                "type": "grid",
                "column_span": 2,
                "cards": [
                    {"type": "heading", "heading": t["history"], "heading_style": "subtitle"},
                    *history,
                ],
            }
        )
    return sections


def build_config(hass: HomeAssistant) -> dict[str, Any]:
    """The whole dashboard: one view per tub."""
    t = _text(hass)
    tubs = find_tubs(hass)
    if not tubs:
        return {
            "title": t["title"],
            "views": [{"title": t["title"], "icon": ICON, "type": "panel",
                       "cards": [{"type": "markdown", "content": t["none"]}]}],
        }
    return {
        "title": t["title"],
        "views": [
            {
                "title": tub["name"] or t["title"],
                "path": "pottur" if i == 0 else f"pottur-{i + 1}",
                "type": "sections",
                "max_columns": 2,
                "sections": tub_sections(tub, t, _short_names(hass, tub)),
            }
            for i, tub in enumerate(tubs)
        ],
    }


# ------------------------------------------------------------------------------ registration


def _make_dashboard(hass: HomeAssistant) -> Any:
    """A read-only Lovelace config object whose content is generated on every load."""
    from homeassistant.components.lovelace.dashboard import LovelaceConfig

    class SnjalltDashboard(LovelaceConfig):
        def __init__(self) -> None:
            super().__init__(hass, URL_PATH, {"mode": "yaml", "title": _text(hass)["title"]})

        @property
        def mode(self) -> str:
            return "yaml"

        async def async_get_info(self) -> dict[str, Any]:
            return {"mode": self.mode, "views": len(build_config(hass)["views"])}

        async def async_load(self, force: bool) -> dict[str, Any]:
            return build_config(hass)

        async def async_json(self, force: bool) -> Any:
            from homeassistant.helpers.json import json_bytes, json_fragment

            return json_fragment(json_bytes(build_config(hass)))

    return SnjalltDashboard()


def _dashboards(hass: HomeAssistant) -> dict[str | None, Any] | None:
    data = hass.data.get("lovelace")
    if data is None:
        return None
    if isinstance(data, dict):  # before Home Assistant 2025.2
        return data.get("dashboards")
    return getattr(data, "dashboards", None)


def async_register_dashboard(hass: HomeAssistant) -> None:
    """Put the tub dashboard in the sidebar. Safe to call more than once."""
    try:
        dashboards = _dashboards(hass)
        if dashboards is None:
            _LOGGER.warning("Lovelace is not loaded; the Snjallt.is dashboard is not added")
            return
        if URL_PATH in dashboards:
            existing = dashboards[URL_PATH]
            if type(existing).__name__ != "SnjalltDashboard":
                _LOGGER.warning(
                    "A dashboard already uses /%s; the Snjallt.is dashboard is not added", URL_PATH
                )
            return
        dashboards[URL_PATH] = _make_dashboard(hass)
        frontend.async_register_built_in_panel(
            hass,
            "lovelace",
            sidebar_title=_text(hass)["title"],
            sidebar_icon=ICON,
            frontend_url_path=URL_PATH,
            config={"mode": "yaml"},
            require_admin=False,
        )
    except Exception:  # noqa: BLE001 - never let the dashboard break the integration
        _LOGGER.warning("Could not add the Snjallt.is dashboard", exc_info=True)


def async_unregister_dashboard(hass: HomeAssistant) -> None:
    """Take the tub dashboard out of the sidebar."""
    try:
        dashboards = _dashboards(hass)
        if dashboards and type(dashboards.get(URL_PATH)).__name__ == "SnjalltDashboard":
            dashboards.pop(URL_PATH)
            frontend.async_remove_panel(hass, URL_PATH)
    except Exception:  # noqa: BLE001
        _LOGGER.warning("Could not remove the Snjallt.is dashboard", exc_info=True)
