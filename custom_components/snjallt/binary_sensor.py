"""Binary sensors: water flowing, and whether the display reaches its Shellys."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SnjalltConfigEntry
from .entity import SnjalltEntity

BINARY_SENSORS = (
    BinarySensorEntityDescription(key="flow", device_class=BinarySensorDeviceClass.RUNNING),
    BinarySensorEntityDescription(key="reachable", device_class=BinarySensorDeviceClass.CONNECTIVITY),
)

_FIELDS = {"flow": "flowOn", "reachable": "reachable"}


async def async_setup_entry(
    hass: HomeAssistant, entry: SnjalltConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    data = entry.runtime_data
    async_add_entities(
        SnjalltBinarySensor(coordinator, data.identity, description)
        for coordinator in data.tubs.values()
        for description in BINARY_SENSORS
    )


class SnjalltBinarySensor(SnjalltEntity, BinarySensorEntity):
    def __init__(self, coordinator, identity, description: BinarySensorEntityDescription) -> None:
        super().__init__(coordinator, identity, description.key)
        self.entity_description = description

    @property
    def is_on(self) -> bool | None:
        value = self.tub_data.get(_FIELDS[self.entity_description.key])
        return None if value is None else bool(value)
