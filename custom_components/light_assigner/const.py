"""Constants for the Light Assigner integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "light_assigner"
NAME: Final = "Light Assigner"
DEFAULT_ICON: Final = "mdi:lightbulb-group"

# Sidebar panel
PANEL_URL_PATH: Final = "light-assigner"
PANEL_COMPONENT_NAME: Final = "light-assigner-panel"
PANEL_TITLE: Final = "Light Assigner"
PANEL_ICON: Final = "mdi:lightbulb-group"
PANEL_STATIC_URL: Final = "/light_assigner_panel"
WS_SUBSCRIBE_OVERVIEW: Final = "light_assigner/subscribe_overview"
WS_ASSIGN_ON_LIGHTS: Final = "light_assigner/assign_on_lights"
WS_SET_OFF_LIGHT: Final = "light_assigner/set_off_light"
WS_REMOVE_FROM_AREA: Final = "light_assigner/remove_from_area"
