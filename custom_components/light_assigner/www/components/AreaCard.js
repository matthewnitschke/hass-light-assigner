/**
 * AreaCard component - area with its lights
 */

import { h } from 'https://esm.sh/preact@10.19.3';
import htm from 'https://esm.sh/htm@3.1.1';
import { WS_ASSIGN_ON_LIGHTS } from '../utils/constants.js';
import { LightRow } from './LightRow.js';

const html = htm.bind(h);

export function AreaCard({ area, hass }) {
  const hasGroup = area.group != null;
  const areaIcon = area.icon || 'mdi:lightbulb-group';
  const groupIcon = hasGroup
    ? area.group.is_on ? areaIcon : 'mdi:lightbulb-group-off'
    : areaIcon;

  const toggleArea = async () => {
    if (!hasGroup) return;
    await hass.callService('light', area.group.is_on ? 'turn_off' : 'turn_on', {
      entity_id: area.group.entity_id,
    });
  };

  const assignOnLights = async () => {
    await hass.callWS({
      type: WS_ASSIGN_ON_LIGHTS,
      area_id: area.area_id,
    });
  };

  return html`
    <section class="card">
      <div class="card-header">
        <ha-icon
          class="area-toggle ${hasGroup && area.group.is_on ? 'on' : ''}"
          icon=${groupIcon}
          onClick=${toggleArea}
        ></ha-icon>
        <h2>${area.name}</h2>
        <div class="card-actions">
          <button class="assign" onClick=${assignOnLights}>
            Assign on lights
          </button>
        </div>
      </div>
      <div class="lights">
        ${area.lights.length > 0
          ? area.lights.map((light) => html`<${LightRow} light=${light} hass=${hass} />`)
          : html`<p class="empty">No lights in this area</p>`}
      </div>
    </section>
  `;
}
