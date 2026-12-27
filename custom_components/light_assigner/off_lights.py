"""Off-light management for Light Assigner."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

OFF_LIGHTS_KEY = "off_lights"


def get_off_lights(entry: ConfigEntry) -> set[str]:
    """Get the set of lights marked as off-only."""
    return set(entry.options.get(OFF_LIGHTS_KEY, []))


def set_off_light(
    hass: HomeAssistant, entry: ConfigEntry, entity_id: str, enabled: bool
) -> None:
    """Mark or unmark a light as off-only."""
    off_lights = get_off_lights(entry)
    if enabled:
        off_lights.add(entity_id)
    else:
        off_lights.discard(entity_id)
    hass.config_entries.async_update_entry(
        entry, options={OFF_LIGHTS_KEY: list(off_lights)}
    )
