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
    color: var(--secondary-text-color, #727272);
    --ha-icon-display: inline-flex;
    width: 24px;
    height: 24px;
  }
  .card-header ha-icon.area-toggle.on {
    color: var(--state-light-on-color, #ffc107);
  }
  .card-header ha-icon.area-toggle {
    cursor: pointer;
  }
  .floor-group {
    margin-bottom: 28px;
  }
  .group-header {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 12px;
  }
  .group-header ha-icon {
    color: var(--secondary-text-color, #727272);
    --ha-icon-display: inline-flex;
    width: 24px;
    height: 24px;
  }
  .group-header ha-icon.floor-toggle.on {
    color: var(--state-light-on-color, #ffc107);
  }
  .group-header ha-icon.floor-toggle {
    cursor: pointer;
  }
  .group-header h2 {
    flex: 1;
    margin: 0;
    font-size: 18px;
    font-weight: 500;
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
  .status {
    color: var(--secondary-text-color, #727272);
    font-size: 14px;
    margin: -8px 0 16px;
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
    position: relative;
  }
  .light-row ha-icon {
    color: var(--secondary-text-color, #727272);
    --ha-icon-display: inline-flex;
    width: 20px;
    height: 20px;
  }
  .light-row ha-icon.light-toggle {
    cursor: pointer;
  }
  .light-row ha-icon.light-toggle.unavailable {
    cursor: not-allowed;
    opacity: 0.5;
  }
  .light-row ha-icon.light-toggle.off-light {
    opacity: 0.6;
  }
  .icon-wrapper {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
  }
  .off-light-indicator {
    position: absolute;
    bottom: -2px;
    right: -2px;
    width: 8px;
    height: 8px;
    background: #2196f3;
    border-radius: 50%;
    border: 1px solid var(--card-background-color, #ffffff);
    pointer-events: none;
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
  .more-menu-button {
    background: none;
    border: none;
    padding: 4px;
    cursor: pointer;
    color: var(--secondary-text-color, #727272);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
  }
  .more-menu-button:hover {
    background: var(--divider-color, #e0e0e0);
  }
  .more-menu {
    position: absolute;
    right: 0;
    top: 100%;
    background: var(--card-background-color, #ffffff);
    border: 1px solid var(--divider-color, #e0e0e0);
    border-radius: 8px;
    box-shadow: 0 2px 8px rgba(0,0,0,0.15);
    z-index: 100;
    min-width: 200px;
  }
  .more-menu-item {
    padding: 10px 16px;
    cursor: pointer;
    color: var(--primary-text-color, #212121);
  }
  .more-menu-item:hover {
    background: var(--divider-color, #e0e0e0);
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
    this._floors = [];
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
          this._floors = message.floors || [];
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
    // Handle icon clicks for toggling lights
    const icon = event.target.closest("ha-icon[data-action='toggle']");
    if (icon && this._hass) {
      const entity = icon.dataset.entity;
      const isOn = icon.dataset.isOn === "true";
      try {
        await this._hass.callService("light", isOn ? "turn_off" : "turn_on", {
          entity_id: entity,
        });
      } catch (err) {
        console.error("Light Assigner: failed to toggle light", err);
      }
      return;
    }

    // Handle more menu toggle
    const menuButton = event.target.closest("button[data-action='toggle-menu']");
    if (menuButton) {
      event.stopPropagation();
      const entityId = menuButton.dataset.entity;
      const menu = menuButton.parentElement.querySelector(`.more-menu[data-entity="${entityId}"]`);
      
      // Close all other menus
      this.shadowRoot.querySelectorAll(".more-menu").forEach((m) => {
        if (m !== menu) m.style.display = "none";
      });
      
      // Toggle this menu
      menu.style.display = menu.style.display === "none" ? "block" : "none";
      return;
    }

    // Handle off-light toggle
    const offLightItem = event.target.closest("div[data-action='toggle-off-light']");
    if (offLightItem && this._hass) {
      event.stopPropagation();
      const entityId = offLightItem.dataset.entity;
      const isCurrentlyOffLight = offLightItem.dataset.current === "true";
      
      try {
        await this._hass.callWS({
          type: "light_assigner/set_off_light",
          entity_id: entityId,
          enabled: !isCurrentlyOffLight,
        });
      } catch (err) {
        console.error("Light Assigner: failed to set off light", err);
      }
      
      // Close the menu
      const menu = offLightItem.closest(".more-menu");
      if (menu) menu.style.display = "none";
      return;
    }

    // Handle remove-from-area
    const removeFromAreaItem = event.target.closest("div[data-action='remove-from-area']");
    if (removeFromAreaItem && this._hass) {
      event.stopPropagation();
      const entityId = removeFromAreaItem.dataset.entity;
      
      try {
        await this._hass.callWS({
          type: "light_assigner/remove_from_area",
          entity_id: entityId,
        });
      } catch (err) {
        console.error("Light Assigner: failed to remove from area", err);
      }
      
      // Close the menu
      const menu = removeFromAreaItem.closest(".more-menu");
      if (menu) menu.style.display = "none";
      return;
    }

    // Close menus when clicking outside
    if (!event.target.closest(".more-menu")) {
      this.shadowRoot.querySelectorAll(".more-menu").forEach((m) => {
        m.style.display = "none";
      });
    }

    // Handle button clicks for other actions
    const button = event.target.closest("button[data-action]");
    if (!button || !this._hass || button.disabled) {
      return;
    }
    if (button.dataset.action === "assign-on") {
      await this._assignOnLights(button.dataset.area, button.dataset.name);
      return;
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

  _renderAreaCard(area) {
    const group = area.group;
    const hasGroup = group != null;
    const baseIcon = area.icon || "mdi:lightbulb-group";
    const areaIcon = hasGroup
      ? group.is_on ? baseIcon : (baseIcon === "mdi:lightbulb-group" ? "mdi:lightbulb-group-off" : baseIcon)
      : baseIcon;
    const areaIconEscaped = escapeHtml(areaIcon);
    const groupIcon = hasGroup
      ? `<ha-icon
          class="area-toggle ${group.is_on ? "on" : ""}"
          icon="${areaIconEscaped}"
          data-action="toggle"
          data-entity="${escapeHtml(group.entity_id)}"
          data-is-on="${group.is_on}"
          title="Turn all lights in ${escapeHtml(area.name)} on or off"
        ></ha-icon>`
      : `<ha-icon icon="${areaIconEscaped}"></ha-icon>`;

    return `
      <section class="card">
        <div class="card-header">
          ${groupIcon}
          <h2>${escapeHtml(area.name)}</h2>
          <div class="card-actions">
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
    `;
  }

  _renderLight(light, isUnassigned = false) {
    const id = escapeHtml(light.entity_id);
    const unavailable = isUnavailable(light);
    const isOffLight = light.is_off_light === true;
    
    const iconClasses = ["light-toggle"];
    if (unavailable) iconClasses.push("unavailable");
    if (isOffLight && !unavailable) iconClasses.push("off-light");
    
    const icon = light.is_on ? "mdi:lightbulb" : "mdi:lightbulb-off";
    const title = unavailable
      ? "Unavailable"
      : isOffLight
      ? "This light only responds to off commands from area/floor actions"
      : light.is_on
      ? "Turn off"
      : "Turn on";

    const moreMenu = isUnassigned
      ? ""
      : `
        <button class="more-menu-button" data-action="toggle-menu" data-entity="${id}">
          <ha-icon icon="mdi:dots-vertical"></ha-icon>
        </button>
        <div class="more-menu" data-entity="${id}" style="display: none;">
          <div class="more-menu-item" data-action="toggle-off-light" data-entity="${id}" data-current="${isOffLight}">
            ${isOffLight ? "Remove Off Light" : "Mark as Off Light"}
          </div>
          <div class="more-menu-item" data-action="remove-from-area" data-entity="${id}">
            Remove from area
          </div>
        </div>
      `;

    const iconHtml = `
        <ha-icon
          class="${iconClasses.join(" ")}"
          icon="${icon}"
          data-action="toggle"
          data-entity="${id}"
          data-is-on="${light.is_on}"
          title="${title}"
        ></ha-icon>
        ${isOffLight ? '<span class="off-light-indicator"></span>' : ""}
      `;

    const iconWrapper = isOffLight
      ? `<span class="icon-wrapper">${iconHtml}</span>`
      : iconHtml;

    return `
      <div class="light-row ${light.is_on ? "on" : ""}">
        ${iconWrapper}
        <div class="light-info">
          <div class="light-name">${escapeHtml(light.name)}</div>
          <div class="light-entity">${id}</div>
        </div>
        ${
          unavailable
            ? `<span class="unavailable-state">${escapeHtml(light.state)}</span>`
            : ""
        }
        ${moreMenu}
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

    const floorAreaIds = new Set(
      this._floors.flatMap((floor) => floor.areas.map((area) => area.area_id)),
    );
    const ungroupedAreas = this._areas.filter(
      (area) => !floorAreaIds.has(area.area_id),
    );
    const areaCards = (areas) =>
      areas.map((area) => this._renderAreaCard(area)).join("");

    const floorSections = this._floors
      .map(
        (floor) => {
          const group = floor.group;
          const hasGroup = group != null;
          const baseFloorIcon = floor.icon || "mdi:layers";
          const floorIcon = hasGroup
            ? group.is_on ? baseFloorIcon : (baseFloorIcon === "mdi:layers" ? "mdi:layers-off" : baseFloorIcon)
            : baseFloorIcon;
          const floorIconEscaped = escapeHtml(floorIcon);
          const groupIcon = hasGroup
            ? `<ha-icon
                class="floor-toggle ${group.is_on ? "on" : ""}"
                icon="${floorIconEscaped}"
                data-action="toggle"
                data-entity="${escapeHtml(group.entity_id)}"
                data-is-on="${group.is_on}"
                title="Turn all lights on ${escapeHtml(floor.name)} on or off"
              ></ha-icon>`
            : `<ha-icon icon="${floorIconEscaped}"></ha-icon>`;

          return `
          <section class="floor-group">
            <div class="group-header">
              ${groupIcon}
              <h2>${escapeHtml(floor.name)}</h2>
            </div>
            <div class="grid">${areaCards(floor.areas)}</div>
          </section>
        `;
        },
      )
      .join("");

    const ungroupedSection = ungroupedAreas.length
      ? this._floors.length
        ? `<section class="floor-group">
            <div class="group-header">
              <ha-icon icon="mdi:home"></ha-icon>
              <h2>Areas without a floor</h2>
            </div>
            <div class="grid">${areaCards(ungroupedAreas)}</div>
          </section>`
        : `<div class="grid">${areaCards(ungroupedAreas)}</div>`
      : "";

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
        <div class="summary">${this._areas.length} areas${this._floors.length ? ` · ${this._floors.length} floors` : ""} · ${onLights} of ${totalLights} lights on</div>
      </div>
      ${this._status ? `<p class="status">${escapeHtml(this._status)}</p>` : ""}
      ${
        this._areas.length
          ? `${floorSections}${ungroupedSection}`
          : `<p class="message">No areas found. Create areas in Settings → Areas & zones.</p>`
      }
      ${unassignedSection}
    `;
  }
}

customElements.define(TAG, LightAssignerPanel);
