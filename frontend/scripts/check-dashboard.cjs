/* Test de l'application rendue à 360 × 740, avec le backend temporaire de test.
   Lancer scripts/dashboard_fixture.py et Expo sur 8082. Aucune collecte réelle. */
/* global map, bikes */
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const context = await browser.newContext({ viewport: { width: 360, height: 740 }, isMobile: true, hasTouch: true, deviceScaleFactor: 1 });
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push(e.message));
  const api = process.env.TEST_APP_API_URL || 'http://192.168.1.22:8000';
  const fixture = process.env.TEST_FIXTURE_URL || 'http://127.0.0.1:8001';
  let collects = 0, retries = 0;
  await context.route(api + '/**', async route => {
    const request = route.request();
    if (request.method() === 'POST') {
      if (new URL(request.url()).pathname === '/snapshots') collects++;
      else if (request.url().endsWith('/enrich')) retries++;
    }
    const response = await route.fetch({ url: request.url().replace(api, fixture) });
    await route.fulfill({ response });
  });
  const cdp = await context.newCDPSession(page);
  async function swipe(x1, y1, x2, y2) {
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchStart', touchPoints: [{ x: x1, y: y1 }] });
    for (let i = 1; i <= 10; i++) {
      await cdp.send('Input.dispatchTouchEvent', { type: 'touchMove', touchPoints: [{ x: x1 + (x2-x1)*i/10, y: y1 + (y2-y1)*i/10 }] });
      await page.waitForTimeout(16);
    }
    await cdp.send('Input.dispatchTouchEvent', { type: 'touchEnd', touchPoints: [] });
  }
  const out = path.resolve(__dirname, '../../outputs/validation_dashboard');
  fs.mkdirSync(out, { recursive: true });
  try {
    await page.goto(process.env.TEST_APP_URL || 'http://127.0.0.1:8082');
    const button = page.getByRole('button', { name: 'Nouveau snapshot', exact: true });
    await button.waitFor({ timeout: 90000 });
    await page.waitForFunction(() => !document.body.innerText.includes('Chargement du relevé…'));
    assert.equal(new URL(page.url()).pathname, '/');
    await button.click();
    await page.getByText('Météo indisponible', { exact: true }).first().waitFor();
    const time = await page.getByTestId('snapshot-time').innerText();
    await page.getByRole('tab', { name: /Tableau de bord/ }).click();
    await page.getByText('Disponibilité connue', { exact: true }).waitFor();
    assert.equal(await page.getByText('Pluie et stations vides', { exact: true }).count(), 0);
    const capacity = page.getByTestId('capacity-scatter');
    assert.equal(await capacity.locator('circle[fill-opacity="0.5"]').count(), 5);
    assert.equal(await capacity.locator('circle[fill="#be3744"]').count(), 1);
    await capacity.locator('svg').scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(out, 'capacite_sans_meteo_TEST.png') });
    await capacity.locator('circle[fill-opacity="0.5"]').first().tap();
    const capacityTooltip = page.getByTestId('capacity-scatter-tooltip');
    assert.match(await capacityTooltip.innerText(), /Station TEST 0/);
    assert.match(await capacityTooltip.innerText(), /0 vélos sur 10 places/);
    await capacityTooltip.scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(out, 'capacite_detail_TEST.png') });
    await page.getByTestId('weather-scatter-unavailable').waitFor();
    await page.screenshot({ path: path.join(out, 'dashboard_sans_meteo_TEST.png') });
    await page.getByRole('button', { name: 'Afficher les détails techniques' }).click();
    await page.getByText(/Météo HTTP 403/).waitFor();
    await page.getByRole('button', { name: 'Fermer les détails' }).click();
    await page.getByRole('dialog').waitFor({ state: 'hidden' });
    await page.getByTestId('snapshot-actions').getByRole('button', { name: 'Réessayer la météo du même relevé', exact: true }).click();
    await page.getByText('Pluie et stations vides', { exact: true }).waitFor();
    assert.equal(await page.getByTestId('snapshot-time').innerText(), time);
    const temperature = page.getByTestId('temperature-scatter');
    assert.equal(await temperature.locator('circle[fill-opacity="0.5"]').count(), 3);
    await page.getByText(/3 stations représentées · 2 postes météo distincts/).waitFor();
    await temperature.locator('svg').scrollIntoViewIfNeeded();
    await temperature.locator('circle[fill-opacity="0.5"]').first().tap();
    const weatherTooltip = page.getByTestId('temperature-scatter-tooltip');
    assert.match(await weatherTooltip.innerText(), /0 vélos sur 10 places · 0 %/);
    assert.match(await weatherTooltip.innerText(), /8,5 °C · Poste TEST1 \(TEST1\)/);
    await weatherTooltip.scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(out, 'temperature_nuage_TEST.png') });
    assert.ok(await page.getByText(/Données insuffisantes/).count() > 0);
    await page.screenshot({ path: path.join(out, 'dashboard_meteo_TEST.png') });
    await page.getByTestId('rain-chart').evaluate(el => el.scrollIntoView({ block: 'start' }));
    await page.screenshot({ path: path.join(out, 'pluie_TEST.png') });
    await page.getByTestId('temperature-chart').evaluate(el => el.scrollIntoView({ block: 'start' }));
    await page.screenshot({ path: path.join(out, 'temperature_TEST.png') });
    await swipe(50, 70, 300, 70);
    await page.waitForURL('**/');
    const mapFrame = page.frames().find(frame => /\/map\//.test(frame.url()));
    assert.ok(mapFrame, 'La carte du snapshot doit rester montée');
    await mapFrame.waitForFunction(() => typeof map !== 'undefined' && bikes.getLayers().length === 6);
    const before = await mapFrame.evaluate(() => [map.getCenter().lat, map.getCenter().lng]);
    const iframe = page.locator('iframe');
    const box = await iframe.boundingBox();
    assert.ok(box.height > 250, 'La carte doit avoir la priorité sur petit écran');
    await swipe(100, box.y + box.height * .6, 260, box.y + box.height * .6);
    await page.waitForTimeout(500);
    const after = await mapFrame.evaluate(() => [map.getCenter().lat, map.getCenter().lng]);
    assert.notDeepEqual(before, after, 'Le glissement doit déplacer Leaflet');
    assert.equal(new URL(page.url()).pathname, '/', 'Glisser sur Leaflet ne change pas de page');
    await page.screenshot({ path: path.join(out, 'carte_TEST.png') });
    await swipe(300, 70, 50, 70);
    await page.waitForURL('**/dashboard');
    // Un scroll vertical conserve la page ; un swipe horizontal hors carte revient.
    await swipe(200, 470, 200, 260);
    await page.waitForTimeout(700);
    await page.getByTestId('dashboard-content').evaluate(root => new Promise(resolve => {
      const scroller = Array.from(root.querySelectorAll('div')).find(el => el.scrollHeight > el.clientHeight + 1);
      let last = -1, stable = 0;
      function waitUntilStill() {
        const position = scroller?.scrollTop ?? 0;
        stable = position === last ? stable + 1 : 0; last = position;
        if (stable >= 25) resolve(); else requestAnimationFrame(waitUntilStill);
      }
      waitUntilStill();
    }));
    assert.equal(new URL(page.url()).pathname, '/dashboard');
    await swipe(50, 250, 300, 250);
    await page.waitForURL('**/');
    await page.getByRole('tab', { name: /Tableau de bord/ }).click();
    assert.equal(collects, 1, 'Les changements de page ne collectent pas');
    await button.click();
    await page.waitForFunction(previous => document.querySelector('[data-testid="snapshot-time"]').textContent !== previous, time);
    assert.equal(collects, 2);
    assert.equal(retries, 1);
    await page.getByRole('tab', { name: /Carte/ }).click();
    await page.waitForFunction(() => document.querySelector('iframe').src.includes('snapshot_TEST_2'));
    await page.getByRole('tab', { name: /Tableau de bord/ }).click();
    assert.equal(await page.getByText('16', { exact: true }).count(), 1);
    // Les points et les détails viennent du nouveau snapshot, sans ancienne sélection.
    assert.equal(await page.getByTestId('capacity-scatter-tooltip').count(), 0);
    await capacity.getByRole('button', { name: 'Explorer les stations', exact: true }).click();
    assert.match(await capacityTooltip.innerText(), /1 vélos sur 10 places/);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth > innerWidth), false);
    await context.route(api + '/health', route => route.abort('connectionrefused'));
    await page.getByRole('button', { name: 'Afficher les détails techniques' }).click();
    await page.getByRole('button', { name: 'Vérifier la connexion / charger le dernier résultat' }).click();
    await page.getByText('Connexion au serveur impossible', { exact: true }).waitFor();
    assert.equal(await page.getByText('16', { exact: true }).count(), 1, 'Une erreur réseau conserve les KPI précédents');
    await page.getByRole('button', { name: 'Afficher les détails techniques' }).click();
    await page.getByText(/Backend inaccessible/).waitFor();
    await page.getByRole('button', { name: 'Fermer les détails' }).click();
    await page.getByRole('dialog').waitFor({ state: 'hidden' });
    await page.screenshot({ path: path.join(out, 'dashboard_erreur_reseau_TEST.png') });
    assert.deepEqual(errors, []);
    console.log(JSON.stringify({ viewport: '360x740', collects, retries, capacityWithoutWeather: '5 points, red empty station, tap tooltip ok', temperatureAfterRetry: '3 points, 2 weather stations, tap tooltip ok', tabs: 'ok', headerSwipes: 'both directions', leafletDrag: 'ok', sharedSnapshot: 'ok', weather403ThenRetry: 'ok', javascriptErrors: errors.length }));
  } catch (error) {
    await page.screenshot({ path: path.join(out, 'dernier_echec_TEST.png') });
    throw error;
  } finally { await browser.close(); }
})().catch(error => { console.error(error.stack); process.exitCode = 1; });
