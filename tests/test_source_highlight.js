/** Vérifie le véritable code de surlignage du panneau sans serveur HA. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
class Element {
  constructor(tag) { this.tag = tag; this.children = []; this.textContent = ''; }
  append(child) { this.children.push(child); }
}
let Panel;
const context = {
  HTMLElement: class {},
  customElements: { define(_name, component) { Panel = component; } },
  document: {
    createElement(tag) { return new Element(tag); },
    createTextNode(text) { return {tag: '#text', textContent: text}; },
  },
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../custom_components/dependency_graph/frontend/panel.js'), 'utf8'), context);
const panel = new Panel();
const source = "before states('sensor.room')\n  | float and STATES('sensor.room') | FLOAT <script>alert('x')</script>";
const parent = new Element('section');
panel.sourceBlock(parent, source, {depend_on: [{id: 'sensor.room'}]}, "states('sensor.room') | float");
const nodes = parent.children[0].children;
assert.deepEqual(nodes.filter(n => n.tag === 'strong').map(n => n.textContent),
  ["states('sensor.room')\n  | float", "STATES('sensor.room') | FLOAT"]);
assert.equal(nodes.map(n => n.textContent).join(''), source);
assert.ok(nodes.every(n => ['strong', '#text'].includes(n.tag)));
const literal = new Element('section');
panel.sourceBlock(literal, 'a?b* aXbY a?b*', {}, 'a?b*');
assert.deepEqual(literal.children[0].children.filter(n => n.tag === 'strong').map(n => n.textContent), ['a?b*', 'a?b*']);

// Version du manifeste : affichage dynamique, sans construction de HTML.
const manifestVersion = new Element('span');
panel.$ = id => {
  assert.equal(id, 'manifest-version');
  return manifestVersion;
};
panel.values = {manifest_version: '9.8.7+test'};
panel.renderManifestVersion();
assert.equal(manifestVersion.textContent, '9.8.7+test');
panel.values = {};
panel.renderManifestVersion();
assert.equal(manifestVersion.textContent, '—');
