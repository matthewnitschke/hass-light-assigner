"""Light platform for Light Assigner."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from statistics import fmean
from typing import Any, ClassVar

from homeassistant.components import light as light_component
from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_SUPPORTED_COLOR_MODES,
    ATTR_TRANSITION,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_ON,
    STATE_UNAVAILABLE,
)
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_state_change_event

from . import LightAssignerConfigEntry
from .const import DEFAULT_ICON
from .mapping import LightGroup, light_group_unique_id
from .off_lights import get_off_lights


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: LightAssignerConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one aggregate light per area."""
    groups = (
        *config_entry.runtime_data.areas.values(),
        *config_entry.runtime_data.floors.values(),
    )
    off_lights = get_off_lights(config_entry)
    async_add_entities(
        AreaLight(config_entry, group, off_lights)
        for group in sorted(groups, key=lambda item: item.name)
    )


class AreaLight(LightEntity):
    """A light that controls every light in an area at once."""

    _attr_should_poll = False
    _attr_icon = DEFAULT_ICON
    _attr_supported_color_modes: ClassVar[set[ColorMode]] = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_features: ClassVar[LightEntityFeature] = (
        LightEntityFeature.TRANSITION
    )

    def __init__(
        self,
        config_entry: LightAssignerConfigEntry,
        group: LightGroup,
        off_lights: set[str],
    ) -> None:
        """Initialize the area or floor light."""
        self._config_entry = config_entry
        self._attr_name = group.name
        self._attr_icon = group.icon or DEFAULT_ICON
        self._attr_unique_id = light_group_unique_id(config_entry.entry_id, group)
        self._area_id = group.area_id
        self._entity_ids = group.entity_ids
        self._off_lights = off_lights

    async def async_added_to_hass(self) -> None:
        """Register listeners and assign area lights to their area."""
        self.async_on_remove(
            async_track_state_change_event(
                self.hass, self._entity_ids, self._async_member_state_changed
            )
        )

        if self._area_id is not None:
            registry = er.async_get(self.hass)
            registry_entry = registry.async_get(self.entity_id)
            if registry_entry is not None and registry_entry.area_id != self._area_id:
                registry.async_update_entity(self.entity_id, area_id=self._area_id)

    @property
    def available(self) -> bool:
        """Return True if at least one member light is available."""
        return any(self._is_available(entity_id) for entity_id in self._entity_ids)

    @property
    def is_on(self) -> bool:
        """Return True if any member light is on."""
        return any(self._is_on(entity_id) for entity_id in self._entity_ids)

    @property
    def brightness(self) -> int | None:
        """Return the average brightness of the member lights that are on."""
        if not self.is_on:
            return None

        levels: list[int] = []
        for entity_id in self._entity_ids:
            state = self.hass.states.get(entity_id)
            if state is None or state.state != STATE_ON:
                continue
            if isinstance(level := state.attributes.get(ATTR_BRIGHTNESS), int):
                levels.append(level)

        # Members that cannot report a brightness (for example on/off only
        # lights) are treated as fully on.
        return round(fmean(levels)) if levels else 255

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the member entity ids for debugging and automations."""
        return {ATTR_ENTITY_ID: list(self._entity_ids)}

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn every member light on, optionally at the given brightness."""
        brightness = kwargs.get(ATTR_BRIGHTNESS)
        transition = kwargs.get(ATTR_TRANSITION)

        # Skip lights marked as off-only
        active_lights = [
            entity_id
            for entity_id in self._entity_ids
            if entity_id not in self._off_lights
        ]

        if brightness is None:
            extra: dict[str, Any] = {}
            if transition is not None:
                extra[ATTR_TRANSITION] = transition
            await self._async_call(SERVICE_TURN_ON, active_lights, extra)
            return

        # Only dimmable lights get the brightness, so that on/off only lights
        # are still switched on instead of receiving an unsupported argument.
        dimmable: list[str] = []
        on_off_only: list[str] = []
        for entity_id in active_lights:
            if self._supports_brightness(entity_id):
                dimmable.append(entity_id)
            else:
                on_off_only.append(entity_id)

        dimmable_extra: dict[str, Any] = {ATTR_BRIGHTNESS: brightness}
        if transition is not None:
            dimmable_extra[ATTR_TRANSITION] = transition

        await asyncio.gather(
            self._async_call(SERVICE_TURN_ON, dimmable, dimmable_extra),
            self._async_call(SERVICE_TURN_ON, on_off_only, {}),
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn every member light off."""
        extra: dict[str, Any] = {}
        if (transition := kwargs.get(ATTR_TRANSITION)) is not None:
            extra[ATTR_TRANSITION] = transition

        await self._async_call(SERVICE_TURN_OFF, self._entity_ids, extra)

    @callback
    def _async_member_state_changed(self, _event: Event) -> None:
        """Write our state when a member light changes."""
        self.async_write_ha_state()

    async def _async_call(
        self, service: str, entity_ids: Iterable[str], extra: dict[str, Any]
    ) -> None:
        """Call a light service for the given member entities."""
        targets = list(entity_ids)
        if not targets:
            return

        await self.hass.services.async_call(
            light_component.DOMAIN,
            service,
            {ATTR_ENTITY_ID: targets, **extra},
            blocking=True,
        )

    def _is_on(self, entity_id: str) -> bool:
        """Return True if the given member light is on."""
        state = self.hass.states.get(entity_id)
        return state is not None and state.state == STATE_ON

    def _is_available(self, entity_id: str) -> bool:
        """Return True if the given member light is available."""
        state = self.hass.states.get(entity_id)
        return state is not None and state.state != STATE_UNAVAILABLE

    def _supports_brightness(self, entity_id: str) -> bool:
        """Return True if the given member light supports dimming."""
        state = self.hass.states.get(entity_id)
        if state is None:
            return False

        color_modes = state.attributes.get(ATTR_SUPPORTED_COLOR_MODES) or []
        return (
            any(color_mode != ColorMode.ONOFF for color_mode in color_modes)
            if color_modes
            else True
        )
