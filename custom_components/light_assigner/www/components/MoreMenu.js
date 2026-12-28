/**
 * MoreMenu component - dropdown menu for light options
 */

import { h } from 'https://esm.sh/preact@10.19.3';
import { useState, useEffect, useRef } from 'https://esm.sh/preact@10.19.3/hooks';
import htm from 'https://esm.sh/htm@3.1.1';
import { WS_SET_OFF_LIGHT, WS_REMOVE_FROM_AREA } from '../utils/constants.js';

const html = htm.bind(h);

export function MoreMenu({ light, hass, onClose }) {
  const menuRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        onClose();
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [onClose]);

  const toggleOffLight = async () => {
    await hass.callWS({
      type: WS_SET_OFF_LIGHT,
      entity_id: light.entity_id,
      enabled: !light.is_off_light,
    });
    onClose();
  };

  const removeFromArea = async () => {
    await hass.callWS({
      type: WS_REMOVE_FROM_AREA,
      entity_id: light.entity_id,
    });
    onClose();
  };

  return html`
    <div class="more-menu" ref=${menuRef}>
      <button class="more-menu-item" onClick=${toggleOffLight}>
        ${light.is_off_light ? 'Remove Off Light' : 'Make Off Light'}
      </button>
      <button class="more-menu-item" onClick=${removeFromArea}>
        Remove from area
      </button>
    </div>
  `;
}
