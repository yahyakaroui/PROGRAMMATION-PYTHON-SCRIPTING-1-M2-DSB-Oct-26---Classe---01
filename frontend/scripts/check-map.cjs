/* Test de la carte HTTP sur un écran de téléphone, distinct du test Expo Go physique. */
/* global bikes, weather, map */
const { chromium } = require('playwright');
const fs = require('node:fs');
const path = require('node:path');
const assert = require('node:assert/strict');

(async () => {
  const url = process.env.TEST_API_URL || 'http://127.0.0.1:8000';
  const snapshot = await (await fetch(url + '/snapshots/latest')).json();
  assert.ok(snapshot.id, 'Créer un snapshot via le backend avant ce test');
  const browser = await chromium.launch({channel: 'chrome', headless: true});
  try {
    const page = await browser.newPage({viewport: {width: 390, height: 844}, deviceScaleFactor: 1});
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(url + snapshot.map_url);
    await page.waitForFunction(() => document.getElementById('message').textContent.includes('bornes affichées'));
    await page.waitForFunction(() => Array.from(document.querySelectorAll('.leaflet-tile')).some(t => t.complete && t.naturalWidth > 0));
    const counts = await page.evaluate(() => ({bikes: bikes.getLayers().length, weather: weather.getLayers().length}));
    assert.equal(counts.bikes, snapshot.located_count);
    assert.equal(counts.weather, snapshot.weather_located_count);
    await page.evaluate(() => window.setLayers(false, true));
    assert.equal(await page.evaluate(() => map.hasLayer(weather)), false);
    await page.evaluate(() => {window.setLayers(true, false); window.focusArea('paris');});
    assert.equal(await page.evaluate(() => map.hasLayer(bikes)), false);
    await page.evaluate(() => window.setLayers(true, true));
    if (counts.bikes) {
      await page.evaluate(() => {const marker=bikes.getLayers()[0]; bikes.zoomToShowLayer(marker, () => marker.openPopup());});
      await page.waitForSelector('.leaflet-popup-content');
      assert.match(await page.locator('.leaflet-popup-content').innerText(), /Collecte/);
    }
    assert.deepEqual(errors, []);
    const dossier = path.resolve(__dirname, '../../outputs/validation_mobile');
    fs.mkdirSync(dossier, {recursive: true});
    await page.screenshot({path: path.join(dossier, 'carte_mobile.png')});
    console.log(JSON.stringify({snapshot: snapshot.id, ...counts, javascriptErrors: errors.length, ignTiles: 'loaded'}));
  } finally { await browser.close(); }
})().catch(error => { console.error(error.message); process.exitCode = 1; });
