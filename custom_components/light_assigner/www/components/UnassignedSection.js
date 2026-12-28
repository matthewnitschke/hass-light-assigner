/**
 * UnassignedSection component - lights without an area
 */

import { h } from 'https://esm.sh/preact@10.19.3';
import htm from 'https://esm.sh/htm@3.1.1';
import { LightRow } from './LightRow.js';

const html = htm.bind(h);

export function UnassignedSection({ lights, hass }) {
  if (lights.length === 0) {
    return html`
      <section class="section">
        <h2>
          <ha-icon icon="mdi:layers-minus"></ha-icon>
          Lights without an area
          <span class="count">(0)</span>
        </h2>
        <p class="empty">All lights are assigned to an area</p>
      </section>
    `;
  }

  return html`
    <section class="section">
      <h2>
        <ha-icon icon="mdi:layers-minus"></ha-icon>
        Lights without an area
        <span class="count">(${lights.length})</span>
      </h2>
      <div class="card">
        <div class="lights">
          ${lights.map((light) => html`<${LightRow} light=${light} hass=${hass} />`)}
        </div>
      </div>
    </section>
  `;
}
