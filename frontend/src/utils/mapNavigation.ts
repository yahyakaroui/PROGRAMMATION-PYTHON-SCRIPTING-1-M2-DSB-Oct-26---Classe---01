/** Autoriser la carte initiale et celle d'un snapshot, sur le backend configuré. */
export function isMapNavigationAllowed(value: string, apiUrl: string): boolean {
  if (value === 'about:blank') return true;
  try {
    const target = new URL(value);
    const api = new URL(apiUrl);
    const base = api.pathname.replace(/\/+$/, '');
    return target.origin === api.origin &&
      (target.pathname === `${base}/map` || target.pathname.startsWith(`${base}/map/`));
  } catch {
    return false;
  }
}
