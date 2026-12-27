"""Discovery of light entities by area and floor, and lights with no area.

This module is deliberately free of any platform specific code so that other
domains (switches, fans, ...) can be added to the mapping later on.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import Literal

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr

from .const import DOMAIN


@dataclass(frozen=True, slots=True)
class LightGroup:
    """The lights that make up a single area or floor."""

    kind: Literal["area", "floor"]
    id: str
    name: str
    icon: str | None
    entity_ids: tuple[str, ...]
    area_id: str | None = None


@dataclass(frozen=True, slots=True)
class LightDiscovery:
    """Enabled lights grouped by area and floor, plus those with no area."""

    areas: dict[str, LightGroup]
    floors: dict[str, LightGroup]
    unassigned: tuple[str, ...]


def area_light_unique_id(entry_id: str, area_id: str) -> str:
    """Return the unique id of an area light for a config entry."""
    return f"{entry_id}_{area_id}"


def floor_light_unique_id(entry_id: str, floor_id: str) -> str:
    """Return the unique id of a floor light for a config entry."""
    return f"{entry_id}_floor_{floor_id}"


def light_group_unique_id(entry_id: str, group: LightGroup) -> str:
    """Return the unique id for an area or floor light group."""
    if group.kind == "area":
        return area_light_unique_id(entry_id, group.id)
    return floor_light_unique_id(entry_id, group.id)


def async_discover_lights(hass: HomeAssistant) -> LightDiscovery:
    """Return enabled light entities grouped by area and floor, and unassigned ones.

    An entity belongs to an area when it is enabled, has the light domain and
    resolves to a valid effective area via Home Assistant's registry rules:
    the entity's own area if set, otherwise its device's area (including
    inheritance from a parent device). A floor's lights are the union of the
    lights in all areas assigned to that floor. Entities created by this
    integration are ignored so that generated lights never control themselves.
    Areas and floors without any lights are omitted; lights with no effective
    area are collected in ``unassigned``.
    """
    area_registry = ar.async_get(hass)
    floor_registry = fr.async_get(hass)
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

        area_id = er.async_get_effective_area_id(hass, entity_entry)
        if area_id is None or area_registry.async_get_area(area_id) is None:
            unassigned.append(entity_entry.entity_id)
            continue

        members[area_id].append(entity_entry.entity_id)

    area_lights: dict[str, LightGroup] = {}
    floor_members: defaultdict[str, set[str]] = defaultdict(set)
    for area_id, entity_ids in members.items():
        area = area_registry.async_get_area(area_id)
        if area is None:  # pragma: no cover - guarded above
            continue
        area_lights[area_id] = LightGroup(
            kind="area",
            id=area_id,
            name=area.name,
            icon=area.icon,
            entity_ids=tuple(sorted(entity_ids)),
            area_id=area_id,
        )
        if area.floor_id is not None and floor_registry.async_get_floor(area.floor_id):
            floor_members[area.floor_id].update(entity_ids)

    floor_lights: dict[str, LightGroup] = {}
    for floor_id, entity_ids in floor_members.items():
        floor = floor_registry.async_get_floor(floor_id)
        if floor is None:  # pragma: no cover - guarded above
            continue
        floor_lights[floor_id] = LightGroup(
            kind="floor",
            id=floor_id,
            name=floor.name,
            icon=floor.icon,
            entity_ids=tuple(sorted(entity_ids)),
        )

    return LightDiscovery(
        areas=area_lights,
        floors=floor_lights,
        unassigned=tuple(sorted(unassigned)),
    )
