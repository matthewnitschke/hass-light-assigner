/**
 * UngroupedAreasSection component - areas without a floor
 */

import { h } from 'https://esm.sh/preact@10.19.3';
import htm from 'https://esm.sh/htm@3.1.1';
import { AreaCard } from './AreaCard.js';

const html = htm.bind(h);

export function UngroupedAreasSection({ areas, hass }) {
  if (areas.length === 0) return null;

  return html`
    <section class="floor-group">
      <div class="group-header">
        <ha-icon icon="mdi:home"></ha-icon>
        <h2>Areas without a floor</h2>
      </div>
      <div class="grid">
        ${areas.map((area) => html`<${AreaCard} area=${area} hass=${hass} />`)}
      </div>
    </section>
  `;
}
