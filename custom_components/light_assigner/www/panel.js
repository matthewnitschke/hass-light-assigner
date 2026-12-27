/**
 * Sidebar panel for Light Assigner.
 *
 * Lists every Home Assistant area, the lights inside it and their current
 * states. Updates are pushed by the `light_assigner/subscribe_overview`
 * websocket command, so no polling is needed.
 */

const TAG = "light-assigner-panel";
const WS_ASSIGN_ON_LIGHTS = "light_assigner/assign_on_lights";

const escapeHtml = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (char) =>
    ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    })[char],
  );

const isUnavailable = (light) =>
  light.state === "unavailable" || light.state === "unknown";

const styles = `
  :host {
    display: block;
    box-sizing: border-box;
    min-height: 100%;
    padding: 24px;
    background: var(--primary-background-color, #fafafa);
    color: var(--primary-text-color, #212121);
    font-family: var(--paper-font-body1_-_font-family, Roboto, sans-serif);
  }
  .header {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 20px;
  }
  h1 {
    margin: 0;
    font-size: 24px;
    font-weight: 500;
  }
  .summary {
    color: var(--secondary-text-color, #727272);
    font-size: 14px;
  }
  .grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 16px;
    align-items: start;
  }
  .card {
    background: var(--card-background-color, #ffffff);
    border: 1px solid var(--divider-color, #e0e0e0);
    border-radius: var(--ha-card-border-radius, 12px);
    padding: 16px;
    box-shadow: var(--ha-card-box-shadow, none);
  }
  .card-header {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 12px;
  }
  .card-header ha-icon {
    color: var(--state-light-on-color, #ffc107);
    --ha-icon-display: inline-flex;
    width: 24px;
    height: 24px;
  }
  h2 {
    flex: 1;
    margin: 0;
    font-size: 18px;
    font-weight: 500;
  }
  button {
    cursor: pointer;
    font: inherit;
    border: 1px solid var(--divider-color, #e0e0e0);
    border-radius: 999px;
    background: var(--primary-background-color, #fafafa);
    color: var(--primary-text-color, #212121);
    padding: 4px 14px;
    min-width: 52px;
    text-align: center;
    white-space: nowrap;
  }
  .card-actions {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .card-actions .assign {
    font-size: 12px;
    padding: 4px 10px;
  }
  .status {
    color: var(--secondary-text-color, #727272);
    font-size: 14px;
    margin: -8px 0 16px;
  }
  button.on {
    background: var(--state-light-on-color, #ffc107);
    border-color: var(--state-light-on-color, #ffc107);
    color: #202124;
  }
  button:disabled {
    opacity: 0.4;
    cursor: default;
  }
  .lights {
    display: flex;
    flex-direction: column;
  }
  .light-row {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 0;
    border-top: 1px solid var(--divider-color, #e0e0e0);
  }
  .light-row ha-icon {
    color: var(--secondary-text-color, #727272);
    --ha-icon-display: inline-flex;
    width: 20px;
    height: 20px;
  }
  .light-row.on ha-icon {
    color: var(--state-light-on-color, #ffc107);
  }
  .light-info {
    flex: 1;
    min-width: 0;
  }
  .light-name {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .light-entity {
    color: var(--secondary-text-color, #727272);
    font-size: 12px;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .unavailable-state {
    color: var(--secondary-text-color, #727272);
    font-size: 13px;
    white-space: nowrap;
  }
  .empty {
    color: var(--secondary-text-color, #727272);
    font-size: 14px;
    padding: 8px 0 2px;
  }
  .message {
    color: var(--secondary-text-color, #727272);
    font-size: 15px;
  }
  .section {
    margin-top: 32px;
  }
  .section h2 {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 14px;
    font-size: 20px;
  }
  .section h2 ha-icon {
    color: var(--secondary-text-color, #727272);
    --ha-icon-display: inline-flex;
    width: 22px;
    height: 22px;
  }
  .section .count {
    color: var(--secondary-text-color, #727272);
    font-size: 14px;
    font-weight: 400;
  }
`;

class LightAssignerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._hass = null;
    this._areas = [];
    this._unassigned = [];
    this._loaded = false;
    this._unsubscribe = null;
    this._subscribing = false;
    this._status = "";

    this.shadowRoot.innerHTML = `<style>${styles}</style><div class="root"></div>`;
    this.shadowRoot.addEventListener("click", (event) => this._handleClick(event));
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    if (hass && !this._unsubscribe && !this._subscribing) {
      this._subscribe();
    }
    this._render();
  }

  get hass() {
    return this._hass;
  }

  connectedCallback() {
    if (this._hass && !this._unsubscribe && !this._subscribing) {
      this._subscribe();
    }
  }

  disconnectedCallback() {
    if (this._unsubscribe) {
      this._unsubscribe();
      this._unsubscribe = null;
    }
  }

  async _subscribe() {
    this._subscribing = true;
    try {
      this._unsubscribe = await this._hass.connection.subscribeMessage(
        (message) => {
          this._areas = message.areas || [];
          this._unassigned = message.unassigned || [];
          this._loaded = true;
          this._render();
        },
        { type: "light_assigner/subscribe_overview" },
      );
    } catch (err) {
      console.error("Light Assigner: failed to subscribe to overview", err);
    } finally {
      this._subscribing = false;
    }
  }

  async _handleClick(event) {
    const button = event.target.closest("button[data-action]");
    if (!button || !this._hass || button.disabled) {
      return;
    }
    if (button.dataset.action === "assign-on") {
      await this._assignOnLights(button.dataset.area, button.dataset.name);
      return;
    }
    if (button.dataset.action !== "toggle") {
      return;
    }
    const isOn = button.getAttribute("aria-pressed") === "true";
    try {
      await this._hass.callService("light", isOn ? "turn_off" : "turn_on", {
        entity_id: button.dataset.entity,
      });
    } catch (err) {
      console.error("Light Assigner: failed to toggle light", err);
    }
  }

  async _assignOnLights(areaId, areaName) {
    this._status = `Assigning currently on lights to ${areaName}…`;
    this._render();
    try {
      const result = await this._hass.callWS({
        type: WS_ASSIGN_ON_LIGHTS,
        area_id: areaId,
      });
      const moved = result.moved.length;
      const skipped = result.without_device.length;
      this._status =
        `Moved ${moved} ${moved === 1 ? "light" : "lights"} to ${areaName}` +
        (skipped ? ` · ${skipped} skipped (no device)` : "");
    } catch (err) {
      console.error("Light Assigner: failed to assign on lights", err);
      this._status = "Failed to assign on lights";
    }
    this._render();
    clearTimeout(this._statusTimer);
    this._statusTimer = setTimeout(() => {
      this._status = "";
      this._render();
    }, 4000);
  }

  _renderGroupButton(area) {
    const group = area.group;
    if (!group) {
      return "";
    }
    return `
      <button
        class="power ${group.is_on ? "on" : ""}"
        data-action="toggle"
        data-entity="${escapeHtml(group.entity_id)}"
        aria-pressed="${group.is_on}"
        title="Turn all lights in ${escapeHtml(area.name)} on or off"
      >${group.is_on ? "On" : "Off"}</button>
    `;
  }

  _renderLight(light) {
    const id = escapeHtml(light.entity_id);
    const unavailable = isUnavailable(light);
    return `
      <div class="light-row ${light.is_on ? "on" : ""}">
        <ha-icon icon="${light.is_on ? "mdi:lightbulb" : "mdi:lightbulb-off"}"></ha-icon>
        <div class="light-info">
          <div class="light-name">${escapeHtml(light.name)}</div>
          <div class="light-entity">${id}</div>
        </div>
        ${
          unavailable
            ? `<span class="unavailable-state">${escapeHtml(light.state)}</span>`
            : ""
        }
        <button
          class="${light.is_on ? "on" : ""}"
          data-action="toggle"
          data-entity="${id}"
          aria-pressed="${light.is_on}"
          ${unavailable ? "disabled" : ""}
          title="${light.is_on ? "Turn off" : "Turn on"}"
        >${light.is_on ? "Off" : "On"}</button>
      </div>
    `;
  }

  _render() {
    const root = this.shadowRoot.querySelector(".root");
    if (!root) {
      return;
    }

    if (!this._loaded) {
      root.innerHTML = `<div class="header"><h1>${escapeHtml("Light Assigner")}</h1></div><p class="message">Loading areas…</p>`;
      return;
    }

    const areaLights = this._areas.flatMap((area) => area.lights);
    const allLights = [...areaLights, ...this._unassigned];
    const totalLights = allLights.length;
    const onLights = allLights.filter((light) => light.is_on).length;

    const cards = this._areas
      .map(
        (area) => `
        <section class="card">
          <div class="card-header">
            <ha-icon icon="${escapeHtml(area.icon || "mdi:lightbulb-group")}"></ha-icon>
            <h2>${escapeHtml(area.name)}</h2>
            <div class="card-actions">
              ${this._renderGroupButton(area)}
              <button
                class="assign"
                data-action="assign-on"
                data-area="${escapeHtml(area.area_id)}"
                data-name="${escapeHtml(area.name)}"
                title="Move all currently on lights to ${escapeHtml(area.name)}"
              >Assign on lights</button>
            </div>
          </div>
          <div class="lights">
            ${
              area.lights.length
                ? area.lights.map((light) => this._renderLight(light)).join("")
                : `<p class="empty">No lights in this area</p>`
            }
          </div>
        </section>
      `,
      )
      .join("");

    const unassignedSection = `
      <section class="section">
        <h2>
          <ha-icon icon="mdi:layers-minus"></ha-icon>
          Lights without an area
          <span class="count">(${this._unassigned.length})</span>
        </h2>
        ${
          this._unassigned.length
            ? `<div class="card"><div class="lights">${this._unassigned
                .map((light) => this._renderLight(light))
                .join("")}</div></div>`
            : `<p class="empty">All lights are assigned to an area</p>`
        }
      </section>
    `;

    root.innerHTML = `
      <div class="header">
        <h1>Light Assigner</h1>
        <div class="summary">${this._areas.length} areas · ${onLights} of ${totalLights} lights on</div>
      </div>
      ${this._status ? `<p class="status">${escapeHtml(this._status)}</p>` : ""}
      ${
        this._areas.length
          ? `<div class="grid">${cards}</div>`
          : `<p class="message">No areas found. Create areas in Settings → Areas & zones.</p>`
      }
      ${unassignedSection}
    `;
  }
}

customElements.define(TAG, LightAssignerPanel);
