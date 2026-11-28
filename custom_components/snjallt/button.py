"""Buttons: the phone page's actions, available exactly when the display offers them."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SnjalltConfigEntry
from .const import ACTIONS
from .entity import SnjalltEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: SnjalltConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    data = entry.runtime_data
    async_add_entities(
        SnjalltActionButton(coordinator, data.identity, action)
        for coordinator in data.tubs.values()
        for action in ACTIONS
    )


class SnjalltActionButton(SnjalltEntity, ButtonEntity):
    def __init__(self, coordinator, identity, action: str) -> None:
        super().__init__(coordinator, identity, action)
        self._action = action

    @property
    def available(self) -> bool:
        # Mirrors the phone: a button the current phase does not offer is not shown as usable.
        return super().available and self._action in self.coordinator.available_actions

    async def async_press(self) -> None:
        await self.coordinator.async_press(self._action)
