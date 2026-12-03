/* Données chargées uniquement depuis le backend local ; aucune clé dans cette page. */
const map = L.map('map').setView([46.6, 2.4], 6);
const message = document.getElementById('message');
function notify(type, text) {
  if (window.ReactNativeWebView) window.ReactNativeWebView.postMessage(JSON.stringify({type, message: text}));
}
const ign = L.tileLayer('https://data.geopf.fr/wmts?SERVICE=WMTS&REQUEST=GetTile&VERSION=1.0.0&LAYER=GEOGRAPHICALGRIDSYSTEMS.PLANIGNV2&STYLE=normal&TILEMATRIXSET=PM&TILEMATRIX={z}&TILEROW={y}&TILECOL={x}&FORMAT=image/png', {
  minZoom: 2, maxZoom: 19, attribution: '© <a href="https://www.ign.fr/">IGN</a> — Plan IGN / Géoplateforme'
}).addTo(map);
let tileErrorSent = false;
ign.on('tileerror', () => { if (!tileErrorSent) { notify('error', 'Fond IGN inaccessible. Vérifiez la connexion Internet du téléphone.'); tileErrorSent = true; } });
const weather = L.markerClusterGroup({chunkedLoading: true, maxClusterRadius: 45});
const bikes = L.markerClusterGroup({chunkedLoading: true, maxClusterRadius: 45});
window.setLayers = (meteo, velib) => {
  for (const [layer, visible] of [[weather, meteo], [bikes, velib]]) {
    if (visible && !map.hasLayer(layer)) map.addLayer(layer);
    if (!visible && map.hasLayer(layer)) map.removeLayer(layer);
  }
};
window.focusArea = area => area === 'paris' ? map.setView([48.8566, 2.3522], 11) : map.setView([46.6, 2.4], 6);
// Commandes limitées au parent de l'aperçu web, sans exécution de code reçu.
window.addEventListener('message', event => {
  const data = event.data;
  if (event.source !== window.parent || data?.type !== 'velib-controls') return;
  if (typeof data.meteo === 'boolean' && typeof data.velib === 'boolean') window.setLayers(data.meteo, data.velib);
  if (data.area === 'paris' || data.area === 'france') window.focusArea(data.area);
});
window.setLayers(true, true);
const escape = value => String(value ?? 'non disponible').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const measure = (value, unit) => value === null || value === undefined ? 'non disponible' : `${Number(value).toFixed(1).replace('.', ',')} ${unit}`;
const measures = r => `Température : ${measure(r.temperature_c, '°C')}<br>Humidité : ${measure(r.humidite_pct, '%')}<br>Vent : ${measure(r.vent_kmh, 'km/h')}<br>Précipitations horaires : ${measure(r.precipitations_mm, 'mm')}`;
const reasons = {coordonnees_invalides: 'Coordonnées invalides', aucune_observation_horaire: 'Aucune observation à cette heure', hors_rayon: 'Aucun poste dans le rayon autorisé'};
const id = location.pathname.split('/').pop();
(id === 'map' ? Promise.resolve({velib: [], meteo: []}) : fetch(`/snapshots/${encodeURIComponent(id)}/layers`).then(async response => {
  if (!response.ok) throw new Error('Données de carte indisponibles. Rechargez le dernier snapshot.');
  return response.json();
})).then(data => {
  weather.addLayers(data.meteo.map(r => L.marker([r.lat, r.lon], {icon: L.divIcon({className: 'weather', html: r.temperature_c === null ? '—' : `${Number(r.temperature_c).toFixed(0)}°`, iconSize: [36, 24]})})
    .bindPopup(`<b>Poste météo ${escape(r.id)}</b><br>Observation : ${escape(r.observed_at)}<br>${measures(r)}`)));
  bikes.addLayers(data.velib.map(r => {
    const empty = r.numbikesavailable === 0;
    const popup = `<b>${escape(r.name)}</b><br>Station ${escape(r.stationcode)}<br>Vélos : ${escape(r.numbikesavailable)}${empty ? ' — Station vide' : ''}<br>Collecte : ${escape(r.collected_at)}<br>`;
    const meteo = r.meteo_statut === 'ok' ? `<b>Observation du poste voisin</b><br>${escape(r.meteo_station_nom)} (${escape(r.meteo_station_id)}) — ${measure(r.distance_km, 'km')}<br>Observation : ${escape(r.validity_time)}<br>${measures(r)}` : `<b>Météo indisponible</b><br>${escape(reasons[r.meteo_statut] || r.meteo_statut)}`;
    return L.marker([r.velib_lat, r.velib_lon], {icon: L.divIcon({className: `bike ${empty ? 'empty' : r.meteo_statut !== 'ok' ? 'missing' : ''}`, iconSize: [14, 14]})}).bindPopup(popup + meteo);
  }));
  message.textContent = `${data.meteo.length} postes météo · ${data.velib.length} bornes affichées · rouge : Station vide dans ce snapshot`;
  notify('ready', message.textContent);
}).catch(error => { message.textContent = error.message; notify('error', error.message); });
