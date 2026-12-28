/**
 * LightRow component - single light in an area
 */

import { h } from 'https://esm.sh/preact@10.19.3';
import { useState } from 'https://esm.sh/preact@10.19.3/hooks';
import htm from 'https://esm.sh/htm@3.1.1';
import { isUnavailable } from '../utils/utils.js';
import { MoreMenu } from './MoreMenu.js';

const html = htm.bind(h);

export function LightRow({ light, hass }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const unavailable = isUnavailable(light);
  
  const toggleLight = async () => {
    if (unavailable) return;
    await hass.callService('light', light.is_on ? 'turn_off' : 'turn_on', {
      entity_id: light.entity_id,
    });
  };

  const iconName = light.is_on ? 'mdi:lightbulb' : 'mdi:lightbulb-off';
  const iconClass = `light-toggle ${unavailable ? 'unavailable' : ''} ${light.is_off_light ? 'off-light' : ''}`;

  return html`
    <div class="light-row ${light.is_on ? 'on' : ''}">
      <span class="icon-wrapper" onClick=${toggleLight}>
        <ha-icon class=${iconClass} icon=${iconName}></ha-icon>
        ${light.is_off_light && html`<span class="off-light-indicator"></span>`}
      </span>
      <div class="light-info">
        <div class="light-name">${light.name}</div>
        <div class="light-entity">${light.entity_id}</div>
      </div>
      ${unavailable && html`<span class="unavailable-state">${light.state}</span>`}
      <div class="more-menu-container">
        <ha-icon 
          class="more-menu-button" 
          icon="mdi:dots-vertical"
          onClick=${() => setMenuOpen(!menuOpen)}
        ></ha-icon>
        ${menuOpen && html`<${MoreMenu} light=${light} hass=${hass} onClose=${() => setMenuOpen(false)} />`}
      </div>
    </div>
  `;
}
