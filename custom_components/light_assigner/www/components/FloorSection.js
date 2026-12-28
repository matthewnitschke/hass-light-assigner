/**
 * FloorSection component - floor with its areas
 */

import { h } from 'https://esm.sh/preact@10.19.3';
import htm from 'https://esm.sh/htm@3.1.1';
import { AreaCard } from './AreaCard.js';

const html = htm.bind(h);

export function FloorSection({ floor, hass }) {
  const hasGroup = floor.group != null;
  const floorIcon = floor.icon || 'mdi:layers';
  const groupIcon = hasGroup
    ? floor.group.is_on ? floorIcon : 'mdi:layers-off'
    : floorIcon;

  const toggleFloor = async () => {
    if (!hasGroup) return;
    await hass.callService('light', floor.group.is_on ? 'turn_off' : 'turn_on', {
      entity_id: floor.group.entity_id,
    });
  };

  return html`
    <section class="floor-group">
      <div class="group-header">
        <ha-icon
          class="floor-toggle ${hasGroup && floor.group.is_on ? 'on' : ''}"
          icon=${groupIcon}
          onClick=${toggleFloor}
        ></ha-icon>
        <h2>${floor.name}</h2>
      </div>
      <div class="grid">
        ${floor.areas.map((area) => html`<${AreaCard} area=${area} hass=${hass} />`)}
      </div>
    </section>
  `;
}
