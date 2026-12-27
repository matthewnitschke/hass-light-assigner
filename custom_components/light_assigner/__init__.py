"""The Light Assigner integration."""

from __future__ import annotations

import logging
from collections.abc import Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers.typing import ConfigType

from .mapping import LightDiscovery, async_discover_lights, light_group_unique_id
from .panel import (
    async_register_sidebar_panel,
    async_remove_sidebar_panel,
    async_setup_panel_files,
)

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.LIGHT]

type LightAssignerConfigEntry = ConfigEntry[LightDiscovery]


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    """Set up the panel assets and websocket API."""
    await async_setup_panel_files(hass, _config)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: LightAssignerConfigEntry
) -> bool:
    """Set up Light Assigner from a config entry."""
    entry.runtime_data = async_discover_lights(hass)
    _async_prune_stale_entities(hass, entry)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    await async_register_sidebar_panel(hass)

    entry.async_on_unload(_async_listen_for_registry_changes(hass, entry))
    entry.async_on_unload(lambda: async_remove_sidebar_panel(hass))
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: LightAssignerConfigEntry
) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


@callback
def _async_prune_stale_entities(
    hass: HomeAssistant, entry: LightAssignerConfigEntry
) -> None:
    """Remove entities whose area no longer has any lights."""
    registry = er.async_get(hass)
    valid_unique_ids = {
        light_group_unique_id(entry.entry_id, group)
        for group in (
            *entry.runtime_data.areas.values(),
            *entry.runtime_data.floors.values(),
        )
    }

    for registry_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if (
            registry_entry.domain == "light"
            and registry_entry.unique_id not in valid_unique_ids
        ):
            _LOGGER.debug(
                "Removing stale area light entity %s", registry_entry.entity_id
            )
            registry.async_remove(registry_entry.entity_id)


@callback
def _async_listen_for_registry_changes(
    hass: HomeAssistant, entry: LightAssignerConfigEntry
) -> Callable[[], None]:
    """Reload the entry when the area → light mapping changes."""

    @callback
    def _async_registry_updated(event: Event) -> None:
        if async_discover_lights(hass) != entry.runtime_data:
            hass.config_entries.async_schedule_reload(entry.entry_id)

    unsubs = [
        hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, _async_registry_updated),
        hass.bus.async_listen(
            dr.EVENT_DEVICE_REGISTRY_UPDATED, _async_registry_updated
        ),
        hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, _async_registry_updated
        ),
        hass.bus.async_listen(fr.EVENT_FLOOR_REGISTRY_UPDATED, _async_registry_updated),
    ]

    @callback
    def _async_unsubscribe() -> None:
        for unsub in unsubs:
            unsub()

    return _async_unsubscribe
