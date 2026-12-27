"""Discovery of light entities by area, and lights with no area.

This module is deliberately free of any platform specific code so that other
domains (switches, fans, ...) can be added to the mapping later on.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN


@dataclass(frozen=True, slots=True)
class AreaLights:
    """The lights that make up a single area."""

    area_id: str
    name: str
    icon: str | None
    entity_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class LightDiscovery:
    """Enabled lights grouped by area, plus those with no area."""

    areas: dict[str, AreaLights]
    unassigned: tuple[str, ...]


def area_light_unique_id(entry_id: str, area_id: str) -> str:
    """Return the unique id of an area light for a config entry."""
    return f"{entry_id}_{area_id}"


def async_discover_lights(hass: HomeAssistant) -> LightDiscovery:
    """Return enabled light entities grouped by area and unassigned lights.

    An entity belongs to an area when it is enabled, has the light domain and
    either has an area set directly or inherits one from its device. Entities
    created by this integration are ignored so that the aggregate light never
    ends up controlling itself. Areas without any lights are omitted from
    ``areas``; lights with no valid area are collected in ``unassigned``.
    """
    area_registry = ar.async_get(hass)
    device_registry = dr.async_get(hass)
    entity_registry = er.async_get(hass)

    members: defaultdict[str, list[str]] = defaultdict(list)
    unassigned: list[str] = []

    for entity_entry in entity_registry.entities.values():
        if entity_entry.domain != "light":
            continue
        if entity_entry.platform == DOMAIN:
            continue
        if entity_entry.disabled_by is not None:
            continue

        area_id = entity_entry.area_id
        if area_id is None and entity_entry.device_id is not None:
            device = device_registry.async_get(entity_entry.device_id)
            if device is not None:
                area_id = device.area_id

        if area_id is None or area_registry.async_get_area(area_id) is None:
            unassigned.append(entity_entry.entity_id)
            continue

        members[area_id].append(entity_entry.entity_id)

    area_lights: dict[str, AreaLights] = {}
    for area_id, entity_ids in members.items():
        area = area_registry.async_get_area(area_id)
        if area is None:  # pragma: no cover - guarded above
            continue
        area_lights[area_id] = AreaLights(
            area_id=area_id,
            name=area.name,
            icon=area.icon,
            entity_ids=tuple(sorted(entity_ids)),
        )

    return LightDiscovery(areas=area_lights, unassigned=tuple(sorted(unassigned)))


def async_discover_area_lights(hass: HomeAssistant) -> dict[str, AreaLights]:
    """Return the lights to aggregate, keyed by area id."""
    return async_discover_lights(hass).areas
