"""Sensors: phase, temperatures and fill progress, as the phone page shows them."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SnjalltConfigEntry
from .entity import SnjalltEntity


def _ms_to_dt(value: Any) -> datetime | None:
    if not isinstance(value, (int, float)):
        return None
    return datetime.fromtimestamp(value / 1000, tz=timezone.utc)


@dataclass(frozen=True, kw_only=True)
class SnjalltSensorDescription(SensorEntityDescription):
    value: Callable[[dict[str, Any]], Any]


SENSORS: tuple[SnjalltSensorDescription, ...] = (
    SnjalltSensorDescription(
        key="phase",
        value=lambda d: (d.get("phase") or {}).get("id"),
    ),
    SnjalltSensorDescription(
        key="pot_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value=lambda d: d.get("potTempC"),
    ),
    SnjalltSensorDescription(
        key="flow_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        value=lambda d: d.get("flowTempC"),
    ),
    SnjalltSensorDescription(
        key="fill_started",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda d: _ms_to_dt(d.get("fillStartedAtMs")),
    ),
    SnjalltSensorDescription(
        key="last_fill_completed",
        device_class=SensorDeviceClass.TIMESTAMP,
        value=lambda d: _ms_to_dt(d.get("lastFillCompletedAtMs")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: SnjalltConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    data = entry.runtime_data
    async_add_entities(
        SnjalltSensor(coordinator, data.identity, description)
        for coordinator in data.tubs.values()
        for description in SENSORS
    )


class SnjalltSensor(SnjalltEntity, SensorEntity):
    entity_description: SnjalltSensorDescription

    def __init__(self, coordinator, identity, description: SnjalltSensorDescription) -> None:
        super().__init__(coordinator, identity, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.tub_data)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.key != "phase":
            return None
        d = self.tub_data
        phase = d.get("phase") or {}
        return {
            "label": phase.get("label"),
            "detail": phase.get("detail"),
            "available_actions": d.get("availableActions") or [],
            "last_error": d.get("lastError"),
            "state_seq": d.get("stateSeq"),
            "event_stream": self.coordinator.stream_connected,
        }
