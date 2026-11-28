"""Client for the display's local HTTP API.

Plain LAN HTTP with no credential: Home Assistant is one more anonymous LAN client, with
exactly what a phone on the Wi-Fi has (ADR 016). The display refuses router DNS names in the
Host header, so the host must be an IP address or a `.local` name.
"""

from __future__ import annotations

import asyncio
import json
import logging
from collections.abc import Callable
from typing import Any

import aiohttp

_LOGGER = logging.getLogger(__name__)

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=10)


class SnjalltError(Exception):
    """The display could not be reached or answered with an error."""


class SnjalltRejected(SnjalltError):
    """The display refused the request; the status code is kept in `status`."""

    def __init__(self, status: int, body: dict[str, Any] | None) -> None:
        super().__init__(f"HTTP {status}: {body}")
        self.status = status
        self.body = body or {}


def _prefix(tub: str) -> str:
    return "/api" if tub == "hot" else "/api/cold"


class SnjalltApi:
    """One display, addressed by host and port."""

    def __init__(self, session: aiohttp.ClientSession, host: str, port: int) -> None:
        self._session = session
        self.host = host
        self.port = port

    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    async def _get(self, path: str) -> dict[str, Any]:
        try:
            async with self._session.get(self.base_url + path, timeout=REQUEST_TIMEOUT) as resp:
                if resp.status != 200:
                    raise SnjalltRejected(resp.status, await _json_or_none(resp))
                return await resp.json(content_type=None)
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise SnjalltError(str(err)) from err

    async def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        try:
            # json= sets Content-Type: application/json; the display answers 415 without it.
            async with self._session.post(
                self.base_url + path, json=body, timeout=REQUEST_TIMEOUT
            ) as resp:
                data = await _json_or_none(resp)
                if resp.status != 200:
                    raise SnjalltRejected(resp.status, data)
                return data or {}
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            raise SnjalltError(str(err)) from err

    async def identity(self) -> dict[str, Any]:
        return await self._get("/api/identity")

    async def status(self, tub: str) -> dict[str, Any]:
        return await self._get(f"{_prefix(tub)}/status")

    async def action(self, tub: str, action: str, seq: int | None) -> dict[str, Any]:
        body: dict[str, Any] = {"action": action}
        if seq is not None:
            body["seq"] = seq
        return await self._post(f"{_prefix(tub)}/action", body)

    async def set_target(self, tub: str, temp_c: float) -> dict[str, Any]:
        return await self._post(f"{_prefix(tub)}/target", {"targetTempC": temp_c})

    async def stream(
        self,
        tub: str,
        on_state: Callable[[dict[str, Any]], None],
        on_connected: Callable[[bool], None],
        stop: asyncio.Event,
    ) -> None:
        """Follow the tub's SSE stream until `stop` is set, reconnecting with backoff."""
        retry_s = 3.0
        backoff_s = retry_s
        url = f"{self.base_url}{_prefix(tub)}/events"
        while not stop.is_set():
            try:
                async with self._session.get(
                    url,
                    # The display pings every 25 s, so 60 s of silence means the stream is dead.
                    timeout=aiohttp.ClientTimeout(total=None, sock_read=60),
                    headers={"Accept": "text/event-stream"},
                ) as resp:
                    if resp.status == 503:
                        # The display's per-peer stream budget is full; wait as long as it asks.
                        backoff_s = float(resp.headers.get("Retry-After", 10))
                        raise SnjalltRejected(503, None)
                    if resp.status != 200:
                        raise SnjalltRejected(resp.status, None)
                    on_connected(True)
                    backoff_s = retry_s
                    event_name = "message"
                    data_lines: list[str] = []
                    async for raw in resp.content:
                        if stop.is_set():
                            return
                        line = raw.decode("utf-8", "replace").rstrip("\r\n")
                        if line.startswith("retry:"):
                            try:
                                retry_s = max(1.0, int(line[6:].strip()) / 1000)
                            except ValueError:
                                pass
                        elif line.startswith("event:"):
                            event_name = line[6:].strip()
                        elif line.startswith("data:"):
                            data_lines.append(line[5:].lstrip())
                        elif line == "":
                            payload = "\n".join(data_lines)
                            is_state = event_name == "message"
                            event_name, data_lines = "message", []
                            # Named events (ping) are liveness only.
                            if not is_state or not payload:
                                continue
                            try:
                                parsed = json.loads(payload)
                            except ValueError:
                                continue
                            if isinstance(parsed, dict) and "phase" in parsed:
                                on_state(parsed)
            except asyncio.CancelledError:
                raise
            except Exception as err:  # noqa: BLE001 - any failure means reconnect
                _LOGGER.debug("Event stream %s/%s ended: %s", self.host, tub, err)
            on_connected(False)
            if stop.is_set():
                return
            try:
                await asyncio.wait_for(stop.wait(), timeout=backoff_s)
            except asyncio.TimeoutError:
                pass
            backoff_s = min(max(backoff_s, retry_s) * 2, 60.0)


async def _json_or_none(resp: aiohttp.ClientResponse) -> dict[str, Any] | None:
    try:
        data = await resp.json(content_type=None)
    except (ValueError, aiohttp.ContentTypeError):
        return None
    return data if isinstance(data, dict) else None
