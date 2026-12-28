/**
 * CSS styles for the Light Assigner panel
 */

export const styles = `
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
  .icon-wrapper {
    position: relative;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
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
  .light-row.on ha-icon {
    color: var(--state-light-on-color, #ffc107);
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
  .more-menu-container {
    position: relative;
  }
  .more-menu-button {
    cursor: pointer;
    color: var(--secondary-text-color, #727272);
    --ha-icon-display: inline-flex;
    width: 20px;
    height: 20px;
    padding: 4px;
    border-radius: 50%;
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
    display: block;
    width: 100%;
    text-align: left;
    padding: 10px 16px;
    cursor: pointer;
    color: var(--primary-text-color, #212121);
    background: none;
    border: none;
    font: inherit;
    border-radius: 0;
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
