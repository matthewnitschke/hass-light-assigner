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
    WS_ASSIGN_ON_LIGHTS,
    WS_SUBSCRIBE_OVERVIEW,
)
from custom_components.light_assigner.panel import async_build_overview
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


async def test_assign_on_lights_moves_device_areas(
    hass: HomeAssistant, hass_ws_client
) -> None:
    """Test that assigning on lights updates device areas, not entity areas."""
    areas = ar.async_get(hass)
    living = areas.async_create("Living Room")
    bedroom = areas.async_create("Bedroom")
    devices = dr.async_get(hass)
    entities = er.async_get(hass)

    demo_entry = MockConfigEntry(domain="demo", data={})
    demo_entry.add_to_hass(hass)

    def _device(identifiers: str, area_id: str) -> str:
        device = devices.async_get_or_create(
            config_entry_id=demo_entry.entry_id,
            identifiers={("demo", identifiers)},
        )
        devices.async_update_device(device.id, area_id=area_id)
        return device.id

    bedroom_device = _device("bedroom_device", bedroom.id)
    other_device = _device("other_device", bedroom.id)
    off_device = _device("off_device", bedroom.id)
    child_device = devices.async_get_or_create_child(
        config_entry_id=demo_entry.entry_id,
        identifiers={("demo", "child_device")},
        parent_device_id=bedroom_device,
    )

    bedroom_lamp = _create_light(hass, "bedroom_lamp", device_id=bedroom_device)
    child_lamp = _create_light(hass, "child_lamp", device_id=child_device.id)
    override_lamp = _create_light(hass, "override_lamp", device_id=other_device)
    entities.async_update_entity(override_lamp, name="Override Lamp", area_id=living.id)
    off_lamp = _create_light(hass, "off_lamp", device_id=off_device)
    no_device_lamp = _create_light(hass, "no_device_lamp")

    for entity_id in (bedroom_lamp, child_lamp, override_lamp, no_device_lamp):
        _set_light_state(hass, entity_id)
    _set_light_state(hass, off_lamp, state=STATE_OFF)

    await _setup_integration(hass)

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": WS_ASSIGN_ON_LIGHTS, "area_id": living.id})
    result = await client.receive_json()
    assert result["success"]
    assert set(result["result"]["moved"]) == {
        bedroom_lamp,
        child_lamp,
        override_lamp,
    }
    assert result["result"]["without_device"] == [no_device_lamp]

    # Device areas were updated for every on light with a device.
    assert devices.async_get(bedroom_device).area_id == living.id
    assert devices.async_get(other_device).area_id == living.id
    assert devices.async_get(child_device.id).area_id == living.id
    # Off lights stay where they are; entity-level area overrides are cleared.
    assert devices.async_get(off_device).area_id == bedroom.id
    assert entities.async_get(override_lamp).area_id is None
    assert entities.async_get(no_device_lamp).area_id is None

    await hass.async_block_till_done()
    await hass.async_block_till_done()
    living_info = next(
        area
        for area in async_build_overview(hass)["areas"]
        if area["area_id"] == living.id
    )
    assert set(light["entity_id"] for light in living_info["lights"]) == {
        bedroom_lamp,
        child_lamp,
        override_lamp,
    }
    assert living_info["group"]["entity_id"] == "light.living_room"


async def test_assign_on_lights_rejects_unknown_area(
    hass: HomeAssistant, hass_ws_client
) -> None:
    """Test that an unknown area id returns an error."""
    await _setup_integration(hass)

    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": WS_ASSIGN_ON_LIGHTS, "area_id": "does_not_exist"}
    )
    result = await client.receive_json()
    assert not result["success"]
    assert result["error"]["code"] == "invalid_format"


async def test_websocket_set_off_light(hass: HomeAssistant, hass_ws_client) -> None:
    """Test that the websocket command can set and unset off lights."""
    areas = ar.async_get(hass)
    bedroom = areas.async_create("Bedroom")
    lamp1 = _create_light(hass, "bedroom_lamp1", area_id=bedroom.id)
    lamp2 = _create_light(hass, "bedroom_lamp2", area_id=bedroom.id)
    _set_light_state(hass, lamp1)
    _set_light_state(hass, lamp2)

    entry = await _setup_integration(hass)

    client = await hass_ws_client(hass)

    # Mark lamp1 as off-light
    await client.send_json_auto_id(
        {
            "type": "light_assigner/set_off_light",
            "entity_id": lamp1,
            "enabled": True,
        }
    )
    result = await client.receive_json()
    assert result["success"]

    # Check the config entry was updated
    assert entry.options.get("off_lights") == [lamp1]

    # Check the overview includes the off-light status
    await client.send_json_auto_id({"type": WS_SUBSCRIBE_OVERVIEW})
    assert (await client.receive_json())["success"]
    overview = (await client.receive_json())["event"]
    bedroom_info = next(
        area for area in overview["areas"] if area["area_id"] == bedroom.id
    )
    lamp1_info = next(
        light for light in bedroom_info["lights"] if light["entity_id"] == lamp1
    )
    lamp2_info = next(
        light for light in bedroom_info["lights"] if light["entity_id"] == lamp2
    )
    assert lamp1_info["is_off_light"] is True
    assert lamp2_info["is_off_light"] is False

    # Mark lamp2 as off-light
    await client.send_json_auto_id(
        {
            "type": "light_assigner/set_off_light",
            "entity_id": lamp2,
            "enabled": True,
        }
    )
    result = await client.receive_json()
    assert result["success"]
    assert set(entry.options.get("off_lights")) == {lamp1, lamp2}

    # Unmark lamp1 as off-light
    await client.send_json_auto_id(
        {
            "type": "light_assigner/set_off_light",
            "entity_id": lamp1,
            "enabled": False,
        }
    )
    result = await client.receive_json()
    assert result["success"]
    assert entry.options.get("off_lights") == [lamp2]


async def test_websocket_remove_from_area(hass: HomeAssistant, hass_ws_client) -> None:
    """Test removing a light from its area via websocket."""
    areas = ar.async_get(hass)
    devices = dr.async_get(hass)

    bedroom = areas.async_create("Bedroom")

    # Create a device in the bedroom
    demo_entry = MockConfigEntry(domain="demo", data={})
    demo_entry.add_to_hass(hass)
    device = devices.async_get_or_create(
        config_entry_id=demo_entry.entry_id,
        identifiers={("demo", "bedroom_device")},
    )
    devices.async_update_device(device.id, area_id=bedroom.id)

    # Create a light on that device
    lamp = _create_light(hass, "bedroom_lamp", device_id=device.id)
    _set_light_state(hass, lamp)

    await _setup_integration(hass)

    client = await hass_ws_client(hass)

    # Verify the light is in bedroom
    overview = async_build_overview(hass)
    bedroom_info = next(
        area for area in overview["areas"] if area["area_id"] == bedroom.id
    )
    assert lamp in [light["entity_id"] for light in bedroom_info["lights"]]

    # Remove from area via websocket
    await client.send_json_auto_id(
        {
            "type": "light_assigner/remove_from_area",
            "entity_id": lamp,
        }
    )
    result = await client.receive_json()
    assert result["success"]

    # Verify device area is now None
    updated_device = devices.async_get(device.id)
    assert updated_device.area_id is None

    # Verify the light moved to unassigned
    await hass.async_block_till_done()
    overview = async_build_overview(hass)
    assert lamp in [light["entity_id"] for light in overview["unassigned"]]
    bedroom_info = next(
        area for area in overview["areas"] if area["area_id"] == bedroom.id
    )
    assert lamp not in [light["entity_id"] for light in bedroom_info["lights"]]
