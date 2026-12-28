/**
 * App component - main application
 */

import { h } from 'https://esm.sh/preact@10.19.3';
import { useState, useEffect } from 'https://esm.sh/preact@10.19.3/hooks';
import htm from 'https://esm.sh/htm@3.1.1';
import { WS_SUBSCRIBE_OVERVIEW } from '../utils/constants.js';
import { FloorSection } from './FloorSection.js';
import { UnassignedSection } from './UnassignedSection.js';
import { UngroupedAreasSection } from './UngroupedAreasSection.js';

const html = htm.bind(h);

export function App({ hass }) {
  const [floors, setFloors] = useState([]);
  const [areas, setAreas] = useState([]);
  const [unassigned, setUnassigned] = useState([]);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    if (!hass) return;

    const unsubscribe = hass.connection.subscribeMessage(
      (message) => {
        setFloors(message.floors || []);
        setAreas(message.areas || []);
        setUnassigned(message.unassigned || []);
        setLoaded(true);
      },
      { type: WS_SUBSCRIBE_OVERVIEW }
    );

    return () => {
      unsubscribe.then((unsub) => unsub());
    };
  }, [hass]);

  if (!loaded) {
    return html`
      <div class="header">
        <h1>Light Assigner</h1>
      </div>
      <p class="message">Loading areas…</p>
    `;
  }

  if (areas.length === 0) {
    return html`
      <div class="header">
        <h1>Light Assigner</h1>
      </div>
      <p class="message">No areas found. Create areas in Settings → Areas & zones.</p>
      <${UnassignedSection} lights=${unassigned} hass=${hass} />
    `;
  }

  const areaLights = areas.flatMap((area) => area.lights);
  const allLights = [...areaLights, ...unassigned];
  const totalLights = allLights.length;
  const onLights = allLights.filter((light) => light.is_on).length;

  const floorAreaIds = new Set(floors.flatMap((floor) => floor.areas.map((area) => area.area_id)));
  const ungroupedAreas = areas.filter((area) => !floorAreaIds.has(area.area_id));

  return html`
    <div class="header">
      <h1>Light Assigner</h1>
      <div class="summary">
        ${areas.length} areas${floors.length ? ` · ${floors.length} floors` : ''} · ${onLights} of ${totalLights} lights on
      </div>
    </div>
    
    ${floors.map((floor) => html`<${FloorSection} floor=${floor} hass=${hass} />`)}
    <${UngroupedAreasSection} areas=${ungroupedAreas} hass=${hass} />
    <${UnassignedSection} lights=${unassigned} hass=${hass} />
  `;
}
