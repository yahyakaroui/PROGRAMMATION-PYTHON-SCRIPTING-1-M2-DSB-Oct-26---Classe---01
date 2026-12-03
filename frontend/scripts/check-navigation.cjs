/* Tester le filtre réellement utilisé par la WebView, sans dépendance native. */
const ts = require('typescript');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync(path.join(__dirname, '../src/utils/mapNavigation.ts'), 'utf8');
const javascript = ts.transpileModule(source, {compilerOptions: {module: ts.ModuleKind.CommonJS}}).outputText;
const scope = {exports: {}, URL};
vm.runInNewContext(javascript, scope);
const {isMapNavigationAllowed: allow} = scope.exports;
const api = 'http://10.25.166.185:8000';
for (const url of [api + '/map', api + '/map?revision=&refresh=1', api + '/map/snapshot_123?revision=2', 'about:blank']) {
  assert.equal(allow(url, api), true, url);
}
for (const url of [api + '/maps', api + '/map-other', api + '.example.org/map', 'http://another-host/map', 'not a URL']) {
  assert.equal(allow(url, api), false, url);
}
console.log('Navigation WebView : 9 cas réussis (dont /map initial et paramètres).');
