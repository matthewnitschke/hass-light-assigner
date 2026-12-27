# Light Assigner

Light Assigner is a Home Assistant custom integration that creates **one light
entity per area**. The generated light controls every light in its area as a
group:

- **Turn on** turns on all lights in the area.
- **Turn off** turns off all lights in the area.
- **Brightness** dims all dimmable lights in the area to the same level and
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
area. An entity counts towards an area when:

- it is a `light` entity,
- it is enabled (not disabled in the entity registry),
- and it resolves to an area via Home Assistant's effective area rules: the
  entity's own area if set, otherwise its device's area (including a child
  device inheriting its parent's area).

Areas without any lights do not get an entity.

Entities are named after their area (for example **Living Room** →
`light.living_room`) and are assigned to their area, so they show up on the
area's page. As usual, Home Assistant adds a suffix if that entity ID is
already taken. The entity uses the icon configured for the area (falling back
to `mdi:lightbulb-group` when the area has no icon), so changing an area's icon
also updates its generated light. The entity exposes the member entity IDs in
its `entity_id` state attribute.

The integration watches the area, device and entity registries. When lights or
areas are added, removed, renamed or moved, the generated entities are updated
automatically. Entities for areas that no longer contain lights are removed.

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
Assistant sidebar (`/light-assigner`). It shows:

- **Every area** (including areas with no lights), with its configured area icon.
- The area's generated light in the header, with an on/off switch to control
  the whole area, plus an **Assign on lights** button. Clicking it takes every
  currently on light (regardless of its current area) and moves its **device's**
  area to that area. Lights without a device are skipped; any entity-level area
  override is cleared so the device area takes effect.
- Every light in that area, showing an icon that reflects its state, its name,
  entity ID and an individual on/off button. Unavailable or unknown lights show
  their state text as-is and cannot be toggled.
- A separate **Lights without an area** section at the bottom listing enabled
  lights that have not been assigned to any area, with the same icon, details
  and toggle controls.

The panel is a small vanilla web component served from
`/light_assigner_panel/panel.js` and stays live through the
`light_assigner/subscribe_overview` websocket command. State and registry changes
are pushed to it immediately, with no polling.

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
