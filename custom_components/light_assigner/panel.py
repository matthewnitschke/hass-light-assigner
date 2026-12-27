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
from homeassistant.helpers.typing import ConfigType

from .const import (
    DOMAIN,
    PANEL_COMPONENT_NAME,
    PANEL_ICON,
    PANEL_STATIC_URL,
    PANEL_TITLE,
    PANEL_URL_PATH,
    WS_ASSIGN_ON_LIGHTS,
    WS_SUBSCRIBE_OVERVIEW,
)
from .mapping import async_discover_lights


async def async_setup_panel_files(hass: HomeAssistant, _config: ConfigType) -> None:
    """Serve the panel frontend and register its websocket command."""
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
    hass: HomeAssistant, entity_registry: er.EntityRegistry, entity_id: str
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
    return {
        "entity_id": entity_id,
        "name": name,
        "state": state.state if state else "unavailable",
        "is_on": is_on,
        "brightness": state.attributes.get(ATTR_BRIGHTNESS) if is_on else None,
    }


def async_build_overview(hass: HomeAssistant) -> dict[str, Any]:
    """Return every area, its lights, unassigned lights, and their states."""
    area_registry = ar.async_get(hass)
    entity_registry = er.async_get(hass)
    discovery = async_discover_lights(hass)

    group_ids: dict[str, str] = {}
    for entry in entity_registry.entities.values():
        if entry.platform == DOMAIN and entry.area_id is not None:
            group_ids[entry.area_id] = entry.entity_id

    areas: list[dict[str, Any]] = []
    for area in sorted(area_registry.async_list_areas(), key=lambda item: item.name):
        area_lights = discovery.areas.get(area.id)
        group_id = group_ids.get(area.id)
        areas.append(
            {
                "area_id": area.id,
                "name": area.name,
                "icon": area.icon,
                "group": (
                    _light_summary(hass, entity_registry, group_id)
                    if group_id is not None
                    else None
                ),
                "lights": [
                    _light_summary(hass, entity_registry, entity_id)
                    for entity_id in (
                        area_lights.entity_ids if area_lights is not None else ()
                    )
                ],
            }
        )
    return {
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
