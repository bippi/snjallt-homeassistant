"""Per-tub state: the display's event stream, with a slow poll as fallback."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import SnjalltApi, SnjalltError, SnjalltRejected
from .const import DOMAIN, POLL_INTERVAL_SECONDS

_LOGGER = logging.getLogger(__name__)


class TubCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """The status JSON of one tub, exactly as the phone page sees it."""

    def __init__(self, hass: HomeAssistant, api: SnjalltApi, tub: str) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {api.host} {tub}",
            update_interval=timedelta(seconds=POLL_INTERVAL_SECONDS),
        )
        self.api = api
        self.tub = tub
        self.stream_connected = False
        self._stop = asyncio.Event()

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            return await self.api.status(self.tub)
        except SnjalltError as err:
            raise UpdateFailed(str(err)) from err

    async def async_run_stream(self) -> None:
        await self.api.stream(self.tub, self._on_state, self._on_connected, self._stop)

    def stop_stream(self) -> None:
        self._stop.set()

    def _on_state(self, state: dict[str, Any]) -> None:
        self.async_set_updated_data(state)

    def _on_connected(self, connected: bool) -> None:
        if connected != self.stream_connected:
            _LOGGER.debug("Event stream %s/%s %s", self.api.host, self.tub,
                          "connected" if connected else "lost")
        self.stream_connected = connected

    @property
    def available_actions(self) -> list[str]:
        return list((self.data or {}).get("availableActions") or [])

    async def async_press(self, action: str) -> None:
        """Send an action through the state machine, the way the phone's button does.

        Echoes stateSeq so a press built from a screen the tub has since left is refused
        (409) rather than landing on a phase nobody saw. On that refusal, refresh once and
        retry only if the fresh state still offers the action.
        """
        seq = (self.data or {}).get("stateSeq")
        try:
            await self.api.action(self.tub, action, seq)
        except SnjalltRejected as err:
            if err.status != 409:
                raise HomeAssistantError(f"The display refused {action}: {err.body}") from err
            await self.async_refresh()
            if action not in self.available_actions:
                raise HomeAssistantError(
                    f"{action} is not available in the current phase"
                ) from err
            try:
                await self.api.action(self.tub, action, (self.data or {}).get("stateSeq"))
            except SnjalltError as err2:
                raise HomeAssistantError(f"The display refused {action}: {err2}") from err2
        except SnjalltError as err:
            raise HomeAssistantError(f"Could not reach the display: {err}") from err
        await self.async_request_refresh()

    async def async_set_target(self, temp_c: float) -> None:
        try:
            await self.api.set_target(self.tub, temp_c)
        except SnjalltError as err:
            raise HomeAssistantError(f"Could not set the target: {err}") from err
        await self.async_request_refresh()
