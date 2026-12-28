/**
 * Utility functions
 */

export function isUnavailable(light) {
  return light.state === 'unavailable' || light.state === 'unknown';
}
