"""Sidebar panel and websocket API for Light Assigner."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import voluptuous as vol
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.light import ATTR_BRIGHTNESS
from homeassistant.components.websocket_api import ActiveConnection
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.const import EVENT_STATE_CHANGED, STATE_ON
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers.typing import ConfigType

from .const import (
    DOMAIN,
    PANEL_COMPONENT_NAME,
    PANEL_ICON,
    PANEL_STATIC_URL,
    PANEL_TITLE,
    PANEL_URL_PATH,
    WS_ASSIGN_ON_LIGHTS,
    WS_REMOVE_FROM_AREA,
    WS_SET_OFF_LIGHT,
    WS_SUBSCRIBE_OVERVIEW,
)
from .mapping import LightGroup, async_discover_lights, light_group_unique_id
from .off_lights import get_off_lights, set_off_light


async def async_setup_panel_files(hass: HomeAssistant, _config: ConfigType) -> None:
    """Serve the panel frontend and register its websocket commands."""
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                PANEL_STATIC_URL,
                str(Path(__file__).parent / "www"),
                cache_headers=False,
            )
        ]
    )
    websocket_api.async_register_command(hass, ws_subscribe_overview)
    websocket_api.async_register_command(hass, ws_assign_on_lights)
    websocket_api.async_register_command(hass, ws_set_off_light)
    websocket_api.async_register_command(hass, ws_remove_from_area)


async def async_register_sidebar_panel(hass: HomeAssistant) -> None:
    """Add the Light Assigner panel to the sidebar."""
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL_PATH,
        webcomponent_name=PANEL_COMPONENT_NAME,
        sidebar_title=PANEL_TITLE,
        sidebar_icon=PANEL_ICON,
        module_url=f"{PANEL_STATIC_URL}/panel.js",
    )


@callback
def async_remove_sidebar_panel(hass: HomeAssistant) -> None:
    """Remove the Light Assigner panel from the sidebar."""
    frontend.async_remove_panel(hass, PANEL_URL_PATH, warn_if_unknown=False)


def _light_summary(
    hass: HomeAssistant,
    entity_registry: er.EntityRegistry,
    entity_id: str,
    off_lights: set[str] | None = None,
) -> dict[str, Any]:
    """Return the display details and current state of a light entity."""
    state = hass.states.get(entity_id)
    registry_entry = entity_registry.async_get(entity_id)
    name = (
        (registry_entry.name if registry_entry else None)
        or (state.attributes.get("friendly_name") if state else None)
        or entity_id
    )
    is_on = state is not None and state.state == STATE_ON
    result = {
        "entity_id": entity_id,
        "name": name,
        "state": state.state if state else "unavailable",
        "is_on": is_on,
        "brightness": state.attributes.get(ATTR_BRIGHTNESS) if is_on else None,
    }
    if off_lights is not None:
        result["is_off_light"] = entity_id in off_lights
    return result


def async_build_overview(hass: HomeAssistant) -> dict[str, Any]:
    """Return floors, areas, their lights, unassigned lights, and their states."""
    area_registry = ar.async_get(hass)
    floor_registry = fr.async_get(hass)
    entity_registry = er.async_get(hass)
    discovery = async_discover_lights(hass)

    # Get off_lights from config entries
    off_lights: set[str] = set()
    for entry in hass.config_entries.async_entries(DOMAIN):
        off_lights.update(get_off_lights(entry))

    group_entity_ids = {
        entry.unique_id: entry.entity_id
        for entry in entity_registry.entities.values()
        if entry.platform == DOMAIN
    }
    config_entry_ids = [
        entry.entry_id for entry in hass.config_entries.async_entries(DOMAIN)
    ]

    def _group_id(group: LightGroup) -> str | None:
        for config_entry_id in config_entry_ids:
            if entity_id := group_entity_ids.get(
                light_group_unique_id(config_entry_id, group)
            ):
                return entity_id
        return None

    areas: list[dict[str, Any]] = []
    for area in sorted(area_registry.async_list_areas(), key=lambda item: item.name):
        area_lights = discovery.areas.get(area.id)
        group_id = _group_id(area_lights) if area_lights is not None else None
        areas.append(
            {
                "area_id": area.id,
                "name": area.name,
                "icon": area.icon,
                "floor_id": area.floor_id,
                "group": (
                    _light_summary(hass, entity_registry, group_id)
                    if group_id is not None
                    else None
                ),
                "lights": [
                    _light_summary(hass, entity_registry, entity_id, off_lights)
                    for entity_id in (
                        area_lights.entity_ids if area_lights is not None else ()
                    )
                ],
            }
        )

    floors: list[dict[str, Any]] = []
    for floor in sorted(
        floor_registry.async_list_floors(),
        key=lambda item: (
            item.level is None,
            item.level if item.level is not None else 0,
            item.name,
        ),
    ):
        floor_lights = discovery.floors.get(floor.floor_id)
        group_id = _group_id(floor_lights) if floor_lights is not None else None
        floors.append(
            {
                "floor_id": floor.floor_id,
                "name": floor.name,
                "icon": floor.icon,
                "group": (
                    _light_summary(hass, entity_registry, group_id)
                    if group_id is not None
                    else None
                ),
                "areas": [area for area in areas if area["floor_id"] == floor.floor_id],
            }
        )

    return {
        "floors": floors,
        "areas": areas,
        "unassigned": [
            _light_summary(hass, entity_registry, entity_id)
            for entity_id in discovery.unassigned
        ],
    }


@websocket_api.websocket_command({vol.Required("type"): WS_SUBSCRIBE_OVERVIEW})
@websocket_api.async_response
async def ws_subscribe_overview(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Stream the area/light overview and push updates as states change."""
    relevant_entities: set[str] = set()

    @callback
    def _update_relevant_entities() -> None:
        discovery = async_discover_lights(hass)
        relevant_entities.clear()
        relevant_entities.update(discovery.unassigned)
        for area_lights in discovery.areas.values():
            relevant_entities.update(area_lights.entity_ids)
        for entry in er.async_get(hass).entities.values():
            if entry.platform == DOMAIN:
                relevant_entities.add(entry.entity_id)

    @callback
    def _send_overview(event: Event | None = None) -> None:
        connection.send_message(event_message(msg["id"], async_build_overview(hass)))

    @callback
    def _handle_registry_change(event: Event) -> None:
        _update_relevant_entities()
        _send_overview()

    @callback
    def _handle_state_change(event: Event) -> None:
        if event.data.get("entity_id") in relevant_entities:
            _send_overview()

    _update_relevant_entities()
    unsubs = [
        hass.bus.async_listen(EVENT_STATE_CHANGED, _handle_state_change),
        hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, _handle_registry_change),
        hass.bus.async_listen(
            dr.EVENT_DEVICE_REGISTRY_UPDATED, _handle_registry_change
        ),
        hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, _handle_registry_change
        ),
        hass.bus.async_listen(fr.EVENT_FLOOR_REGISTRY_UPDATED, _handle_registry_change),
    ]

    @callback
    def _unsubscribe() -> None:
        for unsub in unsubs:
            unsub()

    connection.subscriptions[msg["id"]] = _unsubscribe
    connection.send_result(msg["id"])
    _send_overview()


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_ASSIGN_ON_LIGHTS,
        vol.Required("area_id"): cv.string,
    }
)
@callback
def ws_assign_on_lights(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Move the device area of every currently on light to the given area."""
    area_id = msg["area_id"]
    if ar.async_get(hass).async_get_area(area_id) is None:
        raise vol.Invalid(f"Unknown area_id: {area_id}")

    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)
    moved: set[str] = set()
    without_device: set[str] = set()

    for state in hass.states.async_all("light"):
        if state.state != STATE_ON:
            continue
        entity_id = state.entity_id
        entry = entity_registry.async_get(entity_id)
        if entry is None or entry.platform == DOMAIN:
            continue
        if entry.device_id is None:
            without_device.add(entity_id)
            continue
        device = device_registry.async_get(entry.device_id)
        if device is None:
            without_device.add(entity_id)
            continue

        if device.area_id != area_id:
            if isinstance(device, dr.ChildDeviceEntry):
                device_registry.async_update_child_device(device.id, area_id=area_id)
            else:
                device_registry.async_update_device(device.id, area_id=area_id)
        # Clear an entity-level override so the device area governs going forward.
        if entry.area_id is not None:
            entity_registry.async_update_entity(entity_id, area_id=None)
        moved.add(entity_id)

    connection.send_result(
        msg["id"], {"moved": sorted(moved), "without_device": sorted(without_device)}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_SET_OFF_LIGHT,
        vol.Required("entity_id"): cv.string,
        vol.Required("enabled"): cv.boolean,
    }
)
@callback
def ws_set_off_light(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Set or unset a light as off-only."""
    entity_id = msg["entity_id"]
    enabled = msg["enabled"]

    # Find the Light Assigner config entry
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries:
        raise vol.Invalid("No Light Assigner config entry found")

    entry = entries[0]  # There should only be one
    set_off_light(hass, entry, entity_id, enabled)

    connection.send_result(msg["id"], {"entity_id": entity_id, "enabled": enabled})


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_REMOVE_FROM_AREA,
        vol.Required("entity_id"): cv.string,
    }
)
@callback
def ws_remove_from_area(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remove a light's device from its area."""
    entity_id = msg["entity_id"]
    entity_registry = er.async_get(hass)
    device_registry = dr.async_get(hass)

    entry = entity_registry.async_get(entity_id)
    if entry is None:
        raise vol.Invalid(f"Entity {entity_id} not found")

    if entry.device_id is None:
        raise vol.Invalid(f"Entity {entity_id} has no device")

    device = device_registry.async_get(entry.device_id)
    if device is None:
        raise vol.Invalid(f"Device for {entity_id} not found")

    # Set device area to None to unassign
    device_registry.async_update_device(device.id, area_id=None)

    connection.send_result(msg["id"], {"entity_id": entity_id, "device_id": device.id})
