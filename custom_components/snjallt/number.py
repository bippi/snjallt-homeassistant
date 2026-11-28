"""The target temperature, bounded by the band the display publishes.

The display clamps an out-of-band target silently, so the entity takes its bounds from the
status' targetMinC / targetMaxC instead of guessing: the guest band an owner set stays in force.
"""

from __future__ import annotations

from homeassistant.components.number import NumberDeviceClass, NumberEntity, NumberMode
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import SnjalltConfigEntry
from .entity import SnjalltEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: SnjalltConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    data = entry.runtime_data
    async_add_entities(SnjalltTarget(c, data.identity) for c in data.tubs.values())


class SnjalltTarget(SnjalltEntity, NumberEntity):
    _attr_device_class = NumberDeviceClass.TEMPERATURE
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _attr_native_step = 0.5
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, identity) -> None:
        super().__init__(coordinator, identity, "target")

    @property
    def native_value(self) -> float | None:
        return self.tub_data.get("targetTempC")

    @property
    def native_min_value(self) -> float:
        return float(self.tub_data.get("targetMinC", 5.0))

    @property
    def native_max_value(self) -> float:
        return float(self.tub_data.get("targetMaxC", 40.0))

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_target(value)
