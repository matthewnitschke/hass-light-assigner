"""Tests for the Light Assigner sidebar panel and websocket API."""

from __future__ import annotations

from homeassistant.components import frontend
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.light_assigner.const import (
    PANEL_COMPONENT_NAME,
    PANEL_ICON,
    PANEL_STATIC_URL,
    PANEL_TITLE,
    PANEL_URL_PATH,
    WS_SUBSCRIBE_OVERVIEW,
)
from tests.test_light import _create_light, _set_light_state, _setup_integration


async def test_sidebar_panel_registered_and_unloaded(hass: HomeAssistant) -> None:
    """Test that the integration adds a sidebar panel and cleans up on unload."""
    entry = await _setup_integration(hass)

    assert frontend.async_panel_exists(hass, PANEL_URL_PATH)
    panel = hass.data[frontend.DATA_PANELS][PANEL_URL_PATH]
    assert panel.sidebar_title == PANEL_TITLE
    assert panel.sidebar_icon == PANEL_ICON
    assert panel.config["_panel_custom"]["module_url"] == (
        f"{PANEL_STATIC_URL}/panel.js"
    )
    assert PANEL_COMPONENT_NAME == "light-assigner-panel"

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert not frontend.async_panel_exists(hass, PANEL_URL_PATH)


async def test_panel_survives_entry_reload(hass: HomeAssistant) -> None:
    """Test that reloading the config entry re-registers the sidebar panel."""
    entry = await _setup_integration(hass)

    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert frontend.async_panel_exists(hass, PANEL_URL_PATH)


async def test_panel_javascript_is_served(
    hass: HomeAssistant, aiohttp_client, socket_enabled: None
) -> None:
    """Test that the panel frontend module is served from a static path."""
    await _setup_integration(hass)

    client = await aiohttp_client(hass.http.app)
    response = await client.get(f"{PANEL_STATIC_URL}/panel.js")
    assert response.status == 200
    assert PANEL_COMPONENT_NAME in await response.text()


async def test_websocket_overview_lists_all_areas_and_states(
    hass: HomeAssistant, hass_ws_client
) -> None:
    """Test that the overview includes every area and live light states."""
    areas = ar.async_get(hass)
    living_room = areas.async_create("Living Room", icon="mdi:sofa")
    areas.async_create("Bedroom")  # Empty area must still be listed

    lamp = _create_light(hass, "living_lamp", area_id=living_room.id)
    ceiling = _create_light(hass, "living_ceiling", area_id=living_room.id)
    _set_light_state(hass, lamp, brightness=100, color_modes=["brightness"])
    _set_light_state(hass, ceiling, state=STATE_OFF)

    await _setup_integration(hass)

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": WS_SUBSCRIBE_OVERVIEW})
    result = await client.receive_json()
    assert result["success"]

    event = await client.receive_json()
    assert event["type"] == "event"
    overview = event["event"]["areas"]
    assert [area["name"] for area in overview] == ["Bedroom", "Living Room"]

    bedroom, living = overview
    assert bedroom["lights"] == []
    assert bedroom["group"] is None

    assert living["icon"] == "mdi:sofa"
    assert living["group"]["entity_id"] == "light.living_room"
    assert living["group"]["is_on"]
    assert living["group"]["brightness"] == 100
    assert len(living["lights"]) == 2
    lamp_info = next(item for item in living["lights"] if item["entity_id"] == lamp)
    ceiling_info = next(
        item for item in living["lights"] if item["entity_id"] == ceiling
    )
    assert lamp_info["is_on"]
    assert lamp_info["brightness"] == 100
    assert ceiling_info["state"] == "off"
    assert not ceiling_info["is_on"]

    # State changes are pushed to the panel without polling.
    _set_light_state(hass, ceiling, brightness=200, color_modes=["brightness"])
    await hass.async_block_till_done()
    event = await client.receive_json()
    assert event["type"] == "event"
    living = next(
        area for area in event["event"]["areas"] if area["area_id"] == living_room.id
    )
    assert living["group"]["brightness"] == 150
    assert all(light["is_on"] for light in living["lights"])


async def test_websocket_overview_lists_unassigned_lights(
    hass: HomeAssistant, hass_ws_client
) -> None:
    """Test that lights without an area appear in their own live section."""
    areas = ar.async_get(hass)
    bedroom = areas.async_create("Bedroom")

    stray = _create_light(hass, "stray_lamp")
    _create_light(hass, "disabled_lamp", disabled=True)
    _set_light_state(hass, stray, state=STATE_OFF)

    await _setup_integration(hass)

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": WS_SUBSCRIBE_OVERVIEW})
    assert (await client.receive_json())["success"]
    event = await client.receive_json()
    assert event["type"] == "event"

    unassigned = event["event"]["unassigned"]
    assert [light["entity_id"] for light in unassigned] == [stray]
    assert unassigned[0]["state"] == STATE_OFF
    assert not unassigned[0]["is_on"]

    # State changes for unassigned lights are pushed too.
    _set_light_state(hass, stray, brightness=80, color_modes=["brightness"])
    await hass.async_block_till_done()
    event = await client.receive_json()
    assert event["event"]["unassigned"][0]["state"] == STATE_ON
    assert event["event"]["unassigned"][0]["brightness"] == 80

    # Assigning the light to an area moves it out of the unassigned section.
    er.async_get(hass).async_update_entity(stray, area_id=bedroom.id)
    await hass.async_block_till_done()
    await hass.async_block_till_done()
    # Drain any intermediate overview pushed during the config entry reload.
    overview = None
    for _ in range(4):
        event = await client.receive_json()
        overview = event["event"]
        if any(
            light["entity_id"] == stray
            for area in overview["areas"]
            for light in area["lights"]
        ):
            break
    assert overview is not None
    assert overview["unassigned"] == []
    bedroom_info = next(
        area for area in overview["areas"] if area["area_id"] == bedroom.id
    )
    assert [light["entity_id"] for light in bedroom_info["lights"]] == [stray]
    assert bedroom_info["group"]["entity_id"] == "light.bedroom"


async def test_websocket_overview_uses_device_area(
    hass: HomeAssistant, hass_ws_client
) -> None:
    """Test that lights inherit their area from their device, not entity area."""
    areas = ar.async_get(hass)
    bedroom = areas.async_create("Bedroom")
    kitchen = areas.async_create("Kitchen")

    demo_entry = MockConfigEntry(domain="demo", data={})
    demo_entry.add_to_hass(hass)
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=demo_entry.entry_id,
        identifiers={("demo", "bedroom_device")},
    )
    devices.async_update_device(device.id, area_id=bedroom.id)
    # A child device without its own area inherits the parent device's area.
    child = devices.async_get_or_create_child(
        config_entry_id=demo_entry.entry_id,
        identifiers={("demo", "bedroom_child_device")},
        parent_device_id=device.id,
    )

    lamp = _create_light(hass, "device_lamp", device_id=device.id)
    child_lamp = _create_light(hass, "child_lamp", device_id=child.id)
    assert er.async_get(hass).async_get(lamp).area_id is None
    assert er.async_get(hass).async_get(child_lamp).area_id is None
    _set_light_state(hass, lamp, state=STATE_OFF)
    _set_light_state(hass, child_lamp, state=STATE_OFF)

    await _setup_integration(hass)

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": WS_SUBSCRIBE_OVERVIEW})
    assert (await client.receive_json())["success"]
    overview = (await client.receive_json())["event"]

    assert overview["unassigned"] == []
    bedroom_info = next(
        area for area in overview["areas"] if area["area_id"] == bedroom.id
    )
    assert sorted(light["entity_id"] for light in bedroom_info["lights"]) == sorted(
        [lamp, child_lamp]
    )
    assert bedroom_info["group"]["entity_id"] == "light.bedroom"

    # Moving the device to another area updates both the panel and the groups.
    devices.async_update_device(device.id, area_id=kitchen.id)
    await hass.async_block_till_done()
    await hass.async_block_till_done()
    overview = None
    for _ in range(4):
        overview = (await client.receive_json())["event"]
        kitchen_info = next(
            area for area in overview["areas"] if area["area_id"] == kitchen.id
        )
        if kitchen_info["group"] is not None:
            break
    assert overview is not None
    assert overview["unassigned"] == []
    assert sorted(
        light["entity_id"]
        for light in next(
            area for area in overview["areas"] if area["area_id"] == kitchen.id
        )["lights"]
    ) == sorted([lamp, child_lamp])
    assert (
        next(area for area in overview["areas"] if area["area_id"] == bedroom.id)[
            "lights"
        ]
        == []
    )
    assert kitchen_info["group"]["entity_id"] == "light.kitchen"
