# Light Assigner

Light Assigner is a Home Assistant custom integration that creates **one light
entity per area** and **one light entity per floor**. The generated area light
controls every light in its area as a group, and the generated floor light
controls every light on its floor (all lights from all areas assigned to that
floor):

- **Turn on** turns on all lights in the area or floor.
- **Turn off** turns off all lights in the area or floor.
- **Brightness** dims all dimmable lights to the same level and
  switches on/off-only lights without sending them an unsupported brightness
  value.

The generated entity is a regular `light` entity, so it works anywhere a light
works: dashboards, automations, scripts, scenes, Google/Alexa/HomeKit, etc.

## Installation

### HACS

1. Add this repository as a custom repository in HACS:
   <https://github.com/matthewnitschke/hass-light-assigner>
   with category **Integration**.
2. Install **Light Assigner**.
3. Restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration** and search for
   **Light Assigner**.

### Manual

Copy `custom_components/light_assigner` into your Home Assistant
`config/custom_components` directory and restart Home Assistant.

## How it works

Light Assigner reads Home Assistant's registries and groups light entities by
area and floor. An entity counts towards an area when:

- it is a `light` entity,
- it is enabled (not disabled in the entity registry),
- and it resolves to an area via Home Assistant's effective area rules: the
  entity's own area if set, otherwise its device's area (including a child
  device inheriting its parent's area).

A floor's lights are the union of all lights in areas assigned to that floor.
Areas and floors without any lights do not get an entity.

**Area lights** are named after their area (for example **Living Room** →
`light.living_room`) and are assigned to their area, so they show up on the
area's page. **Floor lights** are named after their floor (for example
**Ground Floor** → `light.ground_floor`). As usual, Home Assistant adds a
suffix if an entity ID is already taken. Area lights use the icon configured
for the area (falling back to `mdi:lightbulb-group` when the area has no icon),
and floor lights use the icon configured for the floor (also falling back to
`mdi:lightbulb-group`), so changing an area's or floor's icon updates its
generated light. The entity exposes the member entity IDs in its `entity_id`
state attribute.

The integration watches the area, device, entity and floor registries. When
lights, areas or floors are added, removed, renamed or moved, the generated
entities are updated automatically. Entities for areas or floors that no longer
contain lights are removed.

### Behaviour details

- The area light is **on** when at least one member light is on.
- Its brightness is the average brightness of the member lights that are on
  and report a brightness.
- It supports **brightness only** (no color or color temperature). Colours can
  still be set on the individual member lights.
- `transition` is forwarded to the member lights.
- The entity is unavailable when all of its member lights are unavailable.

## Sidebar UI

Setting up the integration also adds a **Light Assigner** panel to the Home
Assistant sidebar (`/light-assigner`). It organizes areas by floor:

- **Every floor** (that has at least one area with lights), with its configured
  floor icon and a generated floor light that controls all lights on that floor.
- **Areas within each floor**, grouped under their floor. Each area shows its
  configured icon and its generated area light.
- **Areas without a floor** (if any) are shown in a separate section at the top.
- Clicking an area, floor, or light icon toggles the corresponding light or group.
- Each area has an **Assign on lights** button that takes every currently on
  light (regardless of its current area) and moves its **device's** area to
  that area. Lights without a device are skipped; any entity-level area
  override is cleared so the device area takes effect.
- Every light in that area shows an icon that reflects its state, its name, and
  entity ID. Clicking the icon toggles that light. Unavailable or unknown
  lights show their state text as-is and cannot be toggled.
- A separate **Lights without an area** section at the bottom listing enabled
  lights that have not been assigned to any area, with their icon, name, and
  entity ID. Clicking the icon toggles each light.

The panel is built with [Preact](https://preactjs.com/) and [HTM](https://github.com/developit/htm) (hyperscript tagged markup) for a clean, component-based architecture with zero build step. It's served from `/light_assigner_panel/panel.js` and stays live through the `light_assigner/subscribe_overview` websocket command. State and registry changes are pushed to it immediately, with no polling.

### Per-light options

Each light in an area has a **⋮** menu with additional options:

- **Mark as Off Light** / **Remove Off Light**: When a light is marked as an off-light, it will only respond to off commands from area/floor actions. Turning on an area or floor will skip this light, but turning off will still turn it off. Off-lights are indicated with a small blue dot on their icon.
- **Remove from area**: Unassigns the light's device from its area. The light will move to the "Lights without an area" section at the bottom.

## Roadmap

The area → entity mapping is intentionally isolated in
`custom_components/light_assigner/mapping.py` so future versions can add
switches, fans, covers, scenes or per-area configuration without reworking the
platform code.

## Development

The test suite runs against `pytest-homeassistant-custom-component`, which
pins a matching Home Assistant version.

```bash
uv venv --python 3.14
uv pip install -r requirements_test.txt ruff
source .venv/bin/activate
ruff check .
pytest -q
```

## License

MIT
