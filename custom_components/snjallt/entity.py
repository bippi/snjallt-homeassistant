"""Shared entity base: one HA device per tub, so each tub carries its own name."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import TubCoordinator


def tub_device_info(identity: dict[str, Any], coordinator: TubCoordinator) -> DeviceInfo:
    """The HA device for one tub on a display.

    An installer-set name from the display wins. Without one the device takes HA's own
    translated label ("Hot tub" / "Heitur pottur"), the way the phone page localizes its tabs.
    """
    tub = coordinator.tub
    name = (identity.get("tubNames") or {}).get(tub)
    info = DeviceInfo(
        identifiers={(DOMAIN, f"{identity['deviceId']}_{tub}")},
        manufacturer=MANUFACTURER,
        model="Hot Tub Controller",
        sw_version=identity.get("appVersion"),
        configuration_url=coordinator.api.base_url,
    )
    if name:
        info["name"] = name
    else:
        info["translation_key"] = tub
    return info


class SnjalltEntity(CoordinatorEntity[TubCoordinator]):
    _attr_has_entity_name = True

    def __init__(self, coordinator: TubCoordinator, identity: dict[str, Any], key: str) -> None:
        super().__init__(coordinator)
        # Unchanged from the one-device layout, so existing entities keep their history.
        self._attr_unique_id = f"{identity['deviceId']}_{coordinator.tub}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = tub_device_info(identity, coordinator)

    @property
    def tub_data(self) -> dict[str, Any]:
        return self.coordinator.data or {}
