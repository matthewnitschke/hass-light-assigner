"""Tests for the Light Assigner integration."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_SUPPORTED_COLOR_MODES,
    ColorMode,
)
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import (
    ATTR_ENTITY_ID,
    EVENT_CALL_SERVICE,
    STATE_OFF,
    STATE_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.light_assigner.const import DOMAIN
from custom_components.light_assigner.mapping import (
    area_light_unique_id,
    floor_light_unique_id,
)


async def _setup_integration(hass: HomeAssistant) -> MockConfigEntry:
    """Set up the integration and return its config entry."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


def _create_light(
    hass: HomeAssistant,
    unique_id: str,
    *,
    area_id: str | None = None,
    device_id: str | None = None,
    disabled: bool = False,
) -> str:
    """Create a light entity registry entry and return its entity id."""
    registry = er.async_get(hass)
    registry_entry = registry.async_get_or_create(
        "light", "demo", unique_id, suggested_object_id=unique_id
    )

    update: dict[str, Any] = {}
    if area_id is not None:
        update["area_id"] = area_id
    if device_id is not None:
        update["device_id"] = device_id
    if disabled:
        update["disabled_by"] = er.RegistryEntryDisabler.USER
    if update:
        registry.async_update_entity(registry_entry.entity_id, **update)

    return registry_entry.entity_id


def _set_light_state(
    hass: HomeAssistant,
    entity_id: str,
    *,
    state: str = STATE_ON,
    brightness: int | None = None,
    color_modes: list[str] | None = None,
) -> None:
    """Set the state of a fake member light."""
    attributes: dict[str, Any] = {}
    if brightness is not None:
        attributes[ATTR_BRIGHTNESS] = brightness
    if color_modes is not None:
        attributes[ATTR_SUPPORTED_COLOR_MODES] = color_modes
    hass.states.async_set(entity_id, state, attributes)


def _get_area_light_entity_id(
    hass: HomeAssistant, entry: MockConfigEntry, area_id: str
) -> str:
    """Return the generated area light entity id for an area."""
    registry = er.async_get(hass)
    unique_id = area_light_unique_id(entry.entry_id, area_id)
    for registry_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if registry_entry.unique_id == unique_id:
            return registry_entry.entity_id
    raise AssertionError(f"No area light entity for area {area_id}")


def _has_area_light_entity(
    hass: HomeAssistant, entry: MockConfigEntry, area_id: str
) -> bool:
    """Return True if the generated area light entity exists."""
    registry = er.async_get(hass)
    unique_id = area_light_unique_id(entry.entry_id, area_id)
    return any(
        registry_entry.unique_id == unique_id
        for registry_entry in er.async_entries_for_config_entry(
            registry, entry.entry_id
        )
    )


def _get_floor_light_entity_id(
    hass: HomeAssistant, entry: MockConfigEntry, floor_id: str
) -> str | None:
    """Return the generated floor light entity id, if any."""
    registry = er.async_get(hass)
    unique_id = floor_light_unique_id(entry.entry_id, floor_id)
    for registry_entry in er.async_entries_for_config_entry(registry, entry.entry_id):
        if registry_entry.unique_id == unique_id:
            return registry_entry.entity_id
    return None


@contextmanager
def _capture_light_service_calls(hass: HomeAssistant):
    """Capture light service calls made while inside the context."""
    calls: list[tuple[str, dict[str, Any]]] = []

    @callback
    def _capture(event: Event) -> None:
        if event.data.get("domain") != "light":
            return
        calls.append((event.data["service"], event.data["service_data"]))

    unsub = hass.bus.async_listen(EVENT_CALL_SERVICE, _capture)
    try:
        yield calls
    finally:
        unsub()


def _forwarded_calls(
    calls: list[tuple[str, dict[str, Any]]], area_entity_id: str
) -> list[tuple[str, dict[str, Any]]]:
    """Return only calls sent to member entities by the area light."""
    return [
        (service, data)
        for service, data in calls
        if isinstance(data.get(ATTR_ENTITY_ID), list)
        and area_entity_id not in data[ATTR_ENTITY_ID]
    ]


async def test_creates_one_light_per_area_with_lights(hass: HomeAssistant) -> None:
    """Test that one aggregate light is created per populated area."""
    areas = ar.async_get(hass)
    living_room = areas.async_create("Living Room", icon="mdi:sofa")
    bedroom = areas.async_create("Bedroom")
    empty = areas.async_create("Empty Room")

    lamp = _create_light(hass, "living_room_lamp", area_id=living_room.id)
    ceiling = _create_light(hass, "living_room_ceiling", area_id=living_room.id)
    _set_light_state(hass, lamp, brightness=100)
    _set_light_state(hass, ceiling, brightness=200)

    disabled = _create_light(
        hass, "living_room_disabled", area_id=living_room.id, disabled=True
    )
    _set_light_state(hass, disabled)

    # A light that inherits its area from its device.
    demo_entry = MockConfigEntry(domain="demo", data={})
    demo_entry.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=demo_entry.entry_id,
        identifiers={("demo", "bedroom_device")},
    )
    dr.async_get(hass).async_update_device(device.id, area_id=bedroom.id)
    device_lamp = _create_light(hass, "bedroom_lamp", device_id=device.id)
    _set_light_state(hass, device_lamp, brightness=255)

    entry = await _setup_integration(hass)

    living_entity_id = _get_area_light_entity_id(hass, entry, living_room.id)
    bedroom_entity_id = _get_area_light_entity_id(hass, entry, bedroom.id)

    assert living_entity_id == "light.living_room"
    assert bedroom_entity_id == "light.bedroom"

    living_state = hass.states.get(living_entity_id)
    assert living_state is not None
    assert living_state.name == "Living Room"
    assert living_state.attributes["icon"] == "mdi:sofa"
    assert living_state.state == STATE_ON
    assert living_state.attributes[ATTR_ENTITY_ID] == sorted([lamp, ceiling])
    assert ColorMode.BRIGHTNESS in living_state.attributes[ATTR_SUPPORTED_COLOR_MODES]

    bedroom_state = hass.states.get(bedroom_entity_id)
    assert bedroom_state is not None
    assert bedroom_state.attributes["icon"] == "mdi:lightbulb-group"
    assert bedroom_state.attributes[ATTR_ENTITY_ID] == [device_lamp]

    # Areas without lights, including disabled-only areas, do not get entities.
    assert not _has_area_light_entity(hass, entry, empty.id)

    # The generated entity is assigned to the area.
    registry_entry = er.async_get(hass).async_get(living_entity_id)
    assert registry_entry is not None
    assert registry_entry.area_id == living_room.id


async def test_state_and_brightness_follow_members(hass: HomeAssistant) -> None:
    """Test that on/off and brightness are derived from the member lights."""
    area = ar.async_get(hass).async_create("Kitchen")
    one = _create_light(hass, "kitchen_one", area_id=area.id)
    two = _create_light(hass, "kitchen_two", area_id=area.id)

    _set_light_state(hass, one, state=STATE_OFF)
    _set_light_state(hass, two, state=STATE_OFF)
    entry = await _setup_integration(hass)
    entity_id = _get_area_light_entity_id(hass, entry, area.id)

    assert hass.states.get(entity_id).state == STATE_OFF

    _set_light_state(hass, one, brightness=100)
    _set_light_state(hass, two, brightness=200)
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state.state == STATE_ON
    assert state.attributes[ATTR_BRIGHTNESS] == 150

    _set_light_state(hass, two, state=STATE_UNAVAILABLE)
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state.state == STATE_ON
    assert state.attributes[ATTR_BRIGHTNESS] == 100

    _set_light_state(hass, one, state=STATE_OFF)
    _set_light_state(hass, two, state=STATE_UNAVAILABLE)
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state.state == STATE_OFF
    assert state.attributes.get(ATTR_BRIGHTNESS) is None

    _set_light_state(hass, one, state=STATE_UNAVAILABLE)
    _set_light_state(hass, two, state=STATE_UNAVAILABLE)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == STATE_UNAVAILABLE


async def test_turn_on_splits_dimmable_and_on_off_lights(
    hass: HomeAssistant,
) -> None:
    """Test that brightness is only sent to lights that support dimming."""
    area = ar.async_get(hass).async_create("Office")
    dimmable = _create_light(hass, "office_dimmable", area_id=area.id)
    on_off = _create_light(hass, "office_on_off", area_id=area.id)
    _set_light_state(hass, dimmable, color_modes=[ColorMode.BRIGHTNESS])
    _set_light_state(hass, on_off, color_modes=[ColorMode.ONOFF])

    entry = await _setup_integration(hass)
    entity_id = _get_area_light_entity_id(hass, entry, area.id)

    with _capture_light_service_calls(hass) as calls:
        await hass.services.async_call(
            "light",
            "turn_on",
            {ATTR_ENTITY_ID: entity_id, ATTR_BRIGHTNESS: 128},
            blocking=True,
        )

    forwarded = _forwarded_calls(calls, entity_id)
    assert len(forwarded) == 2

    by_target = {tuple(data[ATTR_ENTITY_ID]): data for _, data in forwarded}
    assert by_target[(dimmable,)][ATTR_BRIGHTNESS] == 128
    assert ATTR_BRIGHTNESS not in by_target[(on_off,)]


async def test_turn_on_and_off_control_all_members(hass: HomeAssistant) -> None:
    """Test plain turn on and turn off forward to every member."""
    area = ar.async_get(hass).async_create("Den")
    one = _create_light(hass, "den_one", area_id=area.id)
    two = _create_light(hass, "den_two", area_id=area.id)
    _set_light_state(hass, one, color_modes=[ColorMode.BRIGHTNESS])
    _set_light_state(hass, two, color_modes=[ColorMode.BRIGHTNESS])

    entry = await _setup_integration(hass)
    entity_id = _get_area_light_entity_id(hass, entry, area.id)

    with _capture_light_service_calls(hass) as calls:
        await hass.services.async_call(
            "light", "turn_on", {ATTR_ENTITY_ID: entity_id}, blocking=True
        )

    forwarded = _forwarded_calls(calls, entity_id)
    assert len(forwarded) == 1
    assert forwarded[0][0] == "turn_on"
    assert set(forwarded[0][1][ATTR_ENTITY_ID]) == {one, two}
    assert ATTR_BRIGHTNESS not in forwarded[0][1]

    with _capture_light_service_calls(hass) as calls:
        await hass.services.async_call(
            "light",
            "turn_off",
            {ATTR_ENTITY_ID: entity_id, "transition": 2},
            blocking=True,
        )

    forwarded = _forwarded_calls(calls, entity_id)
    assert len(forwarded) == 1
    assert forwarded[0][0] == "turn_off"
    assert set(forwarded[0][1][ATTR_ENTITY_ID]) == {one, two}
    assert forwarded[0][1]["transition"] == 2


async def test_reloads_when_lights_change(hass: HomeAssistant) -> None:
    """Test that adding and removing lights updates the generated entities."""
    area = ar.async_get(hass).async_create("Study")
    lamp = _create_light(hass, "study_lamp", area_id=area.id)
    _set_light_state(hass, lamp)

    entry = await _setup_integration(hass)
    entity_id = _get_area_light_entity_id(hass, entry, area.id)

    # Add a second light to the area.
    second = _create_light(hass, "study_second", area_id=area.id)
    _set_light_state(hass, second)
    await hass.async_block_till_done()
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.attributes[ATTR_ENTITY_ID] == [lamp, second]

    # Move all lights out of the area: the generated entity is removed.
    registry = er.async_get(hass)
    registry.async_update_entity(lamp, area_id=None)
    registry.async_update_entity(second, area_id=None)
    await hass.async_block_till_done()
    await hass.async_block_till_done()

    assert not _has_area_light_entity(hass, entry, area.id)
    assert hass.states.get(entity_id) is None


async def test_area_rename_updates_generated_entity(hass: HomeAssistant) -> None:
    """Test that renaming an area updates the generated entity's name."""
    area = ar.async_get(hass).async_create("Garage")
    lamp = _create_light(hass, "garage_lamp", area_id=area.id)
    _set_light_state(hass, lamp)

    entry = await _setup_integration(hass)
    entity_id = _get_area_light_entity_id(hass, entry, area.id)
    assert entity_id == "light.garage"
    assert hass.states.get(entity_id).name == "Garage"

    ar.async_get(hass).async_update(area.id, name="Workshop")
    await hass.async_block_till_done()
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.name == "Workshop"


async def test_area_icon_updates_generated_entity(hass: HomeAssistant) -> None:
    """Test that changing an area's icon updates the generated light's icon."""
    area = ar.async_get(hass).async_create("Bedroom", icon="mdi:bed")
    lamp = _create_light(hass, "bedroom_lamp", area_id=area.id)
    _set_light_state(hass, lamp)

    entry = await _setup_integration(hass)
    entity_id = _get_area_light_entity_id(hass, entry, area.id)
    assert hass.states.get(entity_id).attributes["icon"] == "mdi:bed"

    ar.async_get(hass).async_update(area.id, icon="mdi:bed-king")
    await hass.async_block_till_done()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).attributes["icon"] == "mdi:bed-king"

    ar.async_get(hass).async_update(area.id, icon=None)
    await hass.async_block_till_done()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).attributes["icon"] == "mdi:lightbulb-group"


async def test_creates_floor_lights_for_areas_on_floors(
    hass: HomeAssistant,
) -> None:
    """Test that a floor light is created for each floor with lights."""
    floors = fr.async_get(hass)
    areas = ar.async_get(hass)
    ground = floors.async_create("Ground Floor", level=0)
    upstairs = floors.async_create("Upstairs", level=1)

    living = areas.async_create("Living Room", floor_id=ground.floor_id)
    kitchen = areas.async_create("Kitchen", floor_id=ground.floor_id)
    bedroom = areas.async_create("Bedroom", floor_id=upstairs.floor_id)
    ungrouped = areas.async_create("Garage")

    living_lamp = _create_light(hass, "living_lamp", area_id=living.id)
    kitchen_ceiling = _create_light(hass, "kitchen_ceiling", area_id=kitchen.id)
    bedroom_lamp = _create_light(hass, "bedroom_lamp", area_id=bedroom.id)
    garage_lamp = _create_light(hass, "garage_lamp", area_id=ungrouped.id)
    for entity_id in (living_lamp, kitchen_ceiling, bedroom_lamp, garage_lamp):
        _set_light_state(hass, entity_id)

    entry = await _setup_integration(hass)

    # Floor lights are created and contain all lights from their areas.
    ground_entity_id = _get_floor_light_entity_id(hass, entry, ground.floor_id)
    assert ground_entity_id is not None
    assert ground_entity_id == "light.ground_floor"
    ground_state = hass.states.get(ground_entity_id)
    assert ground_state is not None
    assert ground_state.attributes[ATTR_ENTITY_ID] == sorted(
        [living_lamp, kitchen_ceiling]
    )

    upstairs_entity_id = _get_floor_light_entity_id(hass, entry, upstairs.floor_id)
    assert upstairs_entity_id is not None
    assert hass.states.get(upstairs_entity_id).attributes[ATTR_ENTITY_ID] == [
        bedroom_lamp
    ]

    # Areas with no floor get only their own area light, not a floor light.
    assert _get_floor_light_entity_id(hass, entry, ungrouped.id) is None
    assert _get_area_light_entity_id(hass, entry, ungrouped.id) == "light.garage"


async def test_floor_light_controls_all_member_lights(
    hass: HomeAssistant,
) -> None:
    """Test that turning the floor light on/off affects every member light."""
    floors = fr.async_get(hass)
    areas = ar.async_get(hass)
    ground = floors.async_create("Ground Floor", level=0)
    living = areas.async_create("Living Room", floor_id=ground.floor_id)
    kitchen = areas.async_create("Kitchen", floor_id=ground.floor_id)

    living_lamp = _create_light(hass, "living_lamp", area_id=living.id)
    kitchen_ceiling = _create_light(hass, "kitchen_ceiling", area_id=kitchen.id)
    for entity_id in (living_lamp, kitchen_ceiling):
        _set_light_state(hass, entity_id)

    entry = await _setup_integration(hass)
    floor_entity_id = _get_floor_light_entity_id(hass, entry, ground.floor_id)

    with _capture_light_service_calls(hass) as calls:
        await hass.services.async_call(
            "light", "turn_on", {ATTR_ENTITY_ID: floor_entity_id}, blocking=True
        )
    forwarded = _forwarded_calls(calls, floor_entity_id)
    assert len(forwarded) == 1
    assert forwarded[0][0] == "turn_on"
    assert set(forwarded[0][1][ATTR_ENTITY_ID]) == {living_lamp, kitchen_ceiling}


async def test_floor_light_updates_when_areas_change(
    hass: HomeAssistant,
) -> None:
    """Test that moving an area to a floor updates floor lights accordingly."""
    floors = fr.async_get(hass)
    areas = ar.async_get(hass)
    ground = floors.async_create("Ground Floor", level=0)
    living = areas.async_create("Living Room", floor_id=ground.floor_id)
    kitchen = areas.async_create("Kitchen")

    living_lamp = _create_light(hass, "living_lamp", area_id=living.id)
    kitchen_lamp = _create_light(hass, "kitchen_lamp", area_id=kitchen.id)
    for entity_id in (living_lamp, kitchen_lamp):
        _set_light_state(hass, entity_id)

    entry = await _setup_integration(hass)
    floor_entity_id = _get_floor_light_entity_id(hass, entry, ground.floor_id)

    # Initially only living room is on the floor.
    assert hass.states.get(floor_entity_id).attributes[ATTR_ENTITY_ID] == [living_lamp]

    # Move kitchen to the floor: floor light now includes both.
    areas.async_update(kitchen.id, floor_id=ground.floor_id)
    await hass.async_block_till_done()
    await hass.async_block_till_done()
    assert set(hass.states.get(floor_entity_id).attributes[ATTR_ENTITY_ID]) == {
        living_lamp,
        kitchen_lamp,
    }


async def test_off_light_skips_turn_on(hass: HomeAssistant) -> None:
    """Test that lights marked as off-only are skipped when turning on an area."""
    areas = ar.async_get(hass)
    area = areas.async_create("Living Room")

    lamp1 = _create_light(hass, "living_lamp1", area_id=area.id)
    lamp2 = _create_light(hass, "living_lamp2", area_id=area.id)
    lamp3 = _create_light(hass, "living_lamp3", area_id=area.id)
    for entity_id in (lamp1, lamp2, lamp3):
        _set_light_state(hass, entity_id)

    entry = await _setup_integration(hass)

    # Mark lamp2 as off-only and reload
    hass.config_entries.async_update_entry(entry, options={"off_lights": [lamp2]})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    area_entity_id = _get_area_light_entity_id(hass, entry, area.id)

    # Turn on the area light
    with _capture_light_service_calls(hass) as calls:
        await hass.services.async_call(
            "light", "turn_on", {ATTR_ENTITY_ID: area_entity_id}, blocking=True
        )
    forwarded = _forwarded_calls(calls, area_entity_id)
    assert len(forwarded) == 1
    assert forwarded[0][0] == "turn_on"
    # lamp2 should be skipped
    assert set(forwarded[0][1][ATTR_ENTITY_ID]) == {lamp1, lamp3}


async def test_off_light_still_turns_off(hass: HomeAssistant) -> None:
    """Test that lights marked as off-only are still turned off."""
    areas = ar.async_get(hass)
    area = areas.async_create("Living Room")

    lamp1 = _create_light(hass, "living_lamp1", area_id=area.id)
    lamp2 = _create_light(hass, "living_lamp2", area_id=area.id)
    for entity_id in (lamp1, lamp2):
        _set_light_state(hass, entity_id)

    entry = await _setup_integration(hass)

    # Mark lamp2 as off-only and reload
    hass.config_entries.async_update_entry(entry, options={"off_lights": [lamp2]})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    area_entity_id = _get_area_light_entity_id(hass, entry, area.id)

    # Turn off the area light
    with _capture_light_service_calls(hass) as calls:
        await hass.services.async_call(
            "light", "turn_off", {ATTR_ENTITY_ID: area_entity_id}, blocking=True
        )
    forwarded = _forwarded_calls(calls, area_entity_id)
    assert len(forwarded) == 1
    assert forwarded[0][0] == "turn_off"
    # Both lights should be turned off
    assert set(forwarded[0][1][ATTR_ENTITY_ID]) == {lamp1, lamp2}


async def test_off_light_with_brightness(hass: HomeAssistant) -> None:
    """Test that off-lights are skipped when setting brightness."""
    areas = ar.async_get(hass)
    area = areas.async_create("Living Room")

    lamp1 = _create_light(hass, "living_lamp1", area_id=area.id)
    lamp2 = _create_light(hass, "living_lamp2", area_id=area.id)
    for entity_id in (lamp1, lamp2):
        _set_light_state(hass, entity_id, brightness=100)

    entry = await _setup_integration(hass)

    # Mark lamp2 as off-only and reload
    hass.config_entries.async_update_entry(entry, options={"off_lights": [lamp2]})
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    area_entity_id = _get_area_light_entity_id(hass, entry, area.id)

    # Turn on the area light with brightness
    with _capture_light_service_calls(hass) as calls:
        await hass.services.async_call(
            "light",
            "turn_on",
            {ATTR_ENTITY_ID: area_entity_id, ATTR_BRIGHTNESS: 200},
            blocking=True,
        )
    forwarded = _forwarded_calls(calls, area_entity_id)
    assert len(forwarded) == 1
    assert forwarded[0][0] == "turn_on"
    # lamp2 should be skipped
    assert set(forwarded[0][1][ATTR_ENTITY_ID]) == {lamp1}
    assert forwarded[0][1][ATTR_BRIGHTNESS] == 200


async def test_config_flow_single_instance(hass: HomeAssistant) -> None:
    """Test that only one Light Assigner entry can be created."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM

    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Light Assigner"

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "single_instance_allowed"
