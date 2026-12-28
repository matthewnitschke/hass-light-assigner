/**
 * Sidebar panel for Light Assigner - Main entry point
 */

import { h, render } from 'https://esm.sh/preact@10.19.3';
import htm from 'https://esm.sh/htm@3.1.1';
import { App } from './components/App.js';
import { styles } from './utils/styles.js';

const html = htm.bind(h);

class LightAssignerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: 'open' });
    this.shadowRoot.innerHTML = `<style>${styles}</style><div id="root"></div>`;
    this._hass = null;
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  get hass() {
    return this._hass;
  }

  _render() {
    render(html`<${App} hass=${this._hass} />`, this.shadowRoot.getElementById('root'));
  }
}

customElements.define('light-assigner-panel', LightAssignerPanel);
