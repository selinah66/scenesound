/* Exercise the shipped editor export handlers with an offline DOM boundary. */
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const root = path.join(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'editing_workspace/frontend/workspace.js'), 'utf8');
const html = fs.readFileSync(path.join(root, 'editing_workspace/frontend/index.html'), 'utf8');
assert.equal((html.match(/id="export-mix"/g) || []).length, 1);
assert.ok(html.indexOf('id="export-mix"') > html.indexOf('id="timeline-tracks"'));
assert.ok(html.indexOf('id="export-name"') < html.indexOf('id="export-link"'));
assert.ok(html.includes('name="layer-category" type="radio" value="Ambience"'));
assert.ok(html.includes('name="layer-category" type="radio" value="Action &amp; Foley"'));
assert.ok(html.includes('name="layer-category" type="radio" value="Music"'));

const nodes = new Map();
function element(id) {
  if (nodes.has(id)) return nodes.get(id);
  const node = {id, value: '', hidden: false, disabled: false, textContent: '', innerHTML: '',
    options: [], labels: [], style: {}, events: {},
    addEventListener(name, fn) {this.events[name] = fn;},
    setAttribute() {}, removeAttribute() {}, load() {}, pause() {}, focus() {}, select() {},
    getBoundingClientRect() {return {height: 700};}, insertAdjacentElement() {},
    showModal() {this.open = true;}, close() {this.open = false;},
    querySelectorAll() {return [];}, querySelector() {return element(id + '-child');},
  };
  nodes.set(id, node);
  return node;
}
const messages = [];
const listeners = {};
let autoReply = false;
let currentWorkspace;
const parent = {postMessage: message => {
  messages.push(message);
  if (autoReply && message.type === 'streamlit:setComponentValue') {
    setImmediate(() => listeners.message({source: parent, data: {type: 'streamlit:render', args: {
      workspace: currentWorkspace, response: {id: message.value.id, saved: true, message: 'Saved offline'},
    }}}));
  }
}};
let renders = 0;
let uid = 0;
element('format').value = 'wav';
element('scope').value = 'mix';
element('scope').options = [
  {value: 'mix', textContent: 'Full audible mix'}, {value: 'clip', textContent: 'Selected clip'}];
element('export-name').value = 'scenesound_mix';
for (const [id, value] of [['category-ambience', 'Ambience'], ['category-foley', 'Action & Foley'], ['category-music', 'Music']]) {
  element(id).value = value;
}
element('category-music').checked = true;
vm.runInNewContext(source, {
  document: {getElementById: element, querySelector: () => element('workspace'),
    querySelectorAll: () => [], addEventListener() {}, createElement: () => element('created')},
  window: {WorkspaceAudio: {render: async () => {renders++; return {audio: 'unchanged mix'};},
    decode: async () => ({duration: 10}), peaks: () => [.2, .4], audible: () => true},
    parent, addEventListener: (name, fn) => {listeners[name] = fn;}},
  fetch: async () => ({ok: true, headers: {get: () => 'audio/wav'}, arrayBuffer: async () => new ArrayBuffer(8)}),
  URL: {createObjectURL: () => 'blob:prepared-mix', revokeObjectURL() {}},
  ResizeObserver: class {observe() {}}, cancelAnimationFrame() {},
  FileReader: class {
    readAsDataURL() {this.result = 'data:audio/wav;base64,AAAA'; setImmediate(() => this.onload());}
  },
  crypto: {randomUUID: () => 'test-' + (++uid)}, structuredClone, setTimeout, clearTimeout, console,
});

(async () => {
  currentWorkspace = {title: 'Category test', maxSeconds: 30, audio: [
    {id: 'music-source', version: 'saved-music', name: 'Saved music', kind: 'Music', seed: true,
      url: 'data:audio/wav;base64,AAAA'},
    {id: 'ambience-source', name: 'Street', kind: 'Ambience', url: 'data:audio/wav;base64,AAAA'},
  ], library: {}};
  listeners.message({source: parent, data: {type: 'streamlit:render', args: {
    workspace: currentWorkspace, response: {},
  }}});
  await new Promise(setImmediate);
  const writesFor = action => messages.filter(message => message.value?.action === action);
  const submitName = async (name, bin) => {
    element('edit-name').value = name;
    element('name-bin').value = bin;
    await element('name-form').onsubmit({preventDefault() {}, submitter: {disabled: false}});
  };
  autoReply = true;
  element('save-take').onclick();
  await submitName('Session-only variation', 'tense');
  assert.equal(writesFor('library').length, 0, 'An alternative take does not save source labels');
  assert.ok(element('asset-list').innerHTML.includes('Music · 10.0s · This visit'));
  const sourceSelect = element('add-source');
  sourceSelect.options = [{value: 'music-source'}, {value: 'ambience-source'}, {value: 'upload'}];
  const chooseCategory = value => {
    for (const id of ['category-ambience', 'category-foley', 'category-music']) {
      const input = element(id);
      input.checked = input.value === value;
      if (input.checked) input.onchange();
    }
  };
  for (const category of ['Ambience', 'Action & Foley', 'Music']) {
    sourceSelect.value = 'music-source';
    element('add-track').onclick();
    assert.equal(element('category-field').hidden, false);
    assert.equal(element('category-music').checked, true, 'Source provides an initial suggestion only');
    chooseCategory(category);
    // Switching the source must not reset the user's deliberate category.
    sourceSelect.value = 'ambience-source';
    sourceSelect.onchange();
    assert.equal(['category-ambience', 'category-foley', 'category-music']
      .map(element).find(input => input.checked).value, category);
    element('add-name').value = 'Layer ' + category;
    await element('add-form').onsubmit({preventDefault() {}, submitter: {disabled: false}});
    assert.equal(element('add-error').textContent, '');
    assert.equal(element('track-category').textContent, category);
    assert.ok(element('timeline-tracks').innerHTML.includes(`<small>${category.replaceAll('&', '&amp;')}</small>`));
  }
  sourceSelect.value = 'upload';
  element('add-track').onclick();
  chooseCategory('Ambience');
  element('audio-file').files = [{name: 'wind.wav', size: 8, arrayBuffer: async () => new ArrayBuffer(8)}];
  await element('add-form').onsubmit({preventDefault() {}, submitter: {disabled: false}});
  assert.equal(element('track-category').textContent, 'Ambience');
  element('add-take').onclick();
  assert.equal(element('category-field').hidden, true, 'Alternative takes keep their existing track category');
  element('export-mix').onclick();
  assert.equal(element('export-dialog').open, true);
  element('export-name').value = 'My movie soundtrack';
  await element('export-form').onsubmit({preventDefault() {}});
  assert.equal(element('export-link').download, 'My movie soundtrack.wav');
  assert.equal(element('export-link').href, 'blob:prepared-mix');
  assert.equal(element('export-link').hidden, false);
  assert.equal(element('export-audio').src, 'blob:prepared-mix');
  assert.equal(renders, 1);
  for (const [input, expected] of [
    ['Final edit.mp3', 'Final edit.wav'], ['../../bad:name.wav', '_.._bad_name.wav'],
    ['CON', '_CON.wav'], ['', 'scenesound.wav'], ['夜景', '夜景.wav'],
  ]) {
    element('export-name').value = input;
    element('export-name').oninput();
    assert.equal(element('export-link').download, expected);
    assert.equal(element('export-link').href, 'blob:prepared-mix');
  }
  let prevented = false;
  element('export-name').onkeydown({key: 'Enter', preventDefault() {prevented = true;}});
  assert.equal(prevented, true);
  assert.equal(renders, 1, 'Renaming must not render the timeline again');
  assert.equal(messages.filter(message => message.type === 'streamlit:setComponentValue').length, 0);
  element('format').value = 'mp4';
  element('format').onchange();
  assert.equal(element('export-link').hidden, true, 'Do not relabel prepared WAV bytes as MP4');
  assert.equal(element('start-export').disabled, true, 'MP4 still requires matching footage');

  element('new-bin').onclick();
  await submitName('Quiet scenes', 'unsorted');
  const library = writesFor('library').at(-1).value.library;
  assert.equal(library.names['saved-music'], 'Saved music');
  assert.equal(library.assignments['saved-music'], 'unsorted');
  assert.ok(!Object.values(library.names).includes('Session-only variation'));
  const optionIds = slot => [...element('compare-' + slot).innerHTML.matchAll(/<option value="([^"]+)"/g)].map(match => match[1]);
  const assertDistinct = () => {
    const a = element('compare-a').value, b = element('compare-b').value;
    assert.ok(!a || !b || a !== b);
    if (a) assert.ok(!optionIds('b').includes(a));
    if (b) assert.ok(!optionIds('a').includes(b));
  };
  for (const name of ['First mix', 'Second mix', 'Third mix']) {
    const savedBefore = writesFor('stash').length;
    const labelsBefore = writesFor('library').length;
    element('save-mix').onclick();
    await submitName(name, 'unsorted');
    assert.equal(writesFor('stash').length, savedBefore + 1);
    assert.equal(writesFor('library').length, labelsBefore, 'Creating a version only saves the mix');
    assertDistinct();
    if (name === 'First mix') {
      assert.equal(element('compare-b').value, '');
      assert.equal(element('play-b').disabled, true);
    }
  }
  const firstA = element('compare-a').value;
  const firstB = element('compare-b').value;
  // A delayed/stale change must not bypass the filtered dropdown options.
  element('compare-a').onchange({target: {value: firstB}});
  assert.equal(element('compare-a').value, firstA);
  assertDistinct();
  const third = optionIds('a').find(id => id !== firstA);
  assert.ok(third);
  element('compare-a').onchange({target: {value: third}});
  assert.equal(element('compare-a').value, third);
  assertDistinct();
  element('compare-b').onchange({target: {value: third}});
  assert.equal(element('compare-b').value, firstB);
  assertDistinct();
  element('compare-b').onchange({target: {value: firstA}});
  assert.equal(element('compare-b').value, firstA);
  assertDistinct();

  const remove = id => element('asset-list').onclick({target: {
    closest: () => ({dataset: {remove: id}}),
  }});
  const activeTake = [...element('asset-list').innerHTML.matchAll(/<article class="asset">([\s\S]*?)<\/article>/g)]
    .find(match => match[1].includes('<h3>wind</h3>'))[1].match(/data-remove="([^"]+)"/)[1];
  const timeline = element('timeline-tracks').innerHTML;
  const writes = messages.length, rendered = renders;
  remove(activeTake);
  assert.equal(element('remove-dialog').open, true);
  assert.ok(element('asset-list').innerHTML.includes(`data-remove="${activeTake}"`), 'Wait for confirmation');
  element('remove-dialog').close();
  assert.ok(element('asset-list').innerHTML.includes(`data-remove="${activeTake}"`), 'Cancel keeps the version');
  remove(activeTake);
  element('remove-form').onsubmit({preventDefault() {}});
  assert.ok(!element('asset-list').innerHTML.includes(`data-remove="${activeTake}"`));
  assert.equal(element('timeline-tracks').innerHTML, timeline, 'Removing a library take keeps current edits');
  // Mix snapshots that refer to the removed take must still reopen safely.
  element('asset-list').onclick({target: {closest: () => ({dataset: {use: firstA}})}});
  assert.ok(!element('asset-list').innerHTML.includes(`data-remove="${activeTake}"`));
  assert.equal(element('track-category').textContent, 'Music');
  for (const id of [third, firstB, firstA]) {
    remove(id);
    element('remove-form').onsubmit({preventDefault() {}});
    assert.ok(!element('asset-list').innerHTML.includes(`data-remove="${id}"`));
    assertDistinct();
    if (id === firstB) {
      assert.equal(element('compare-a').value || element('compare-b').value, firstA);
      assert.ok(element('play-a').disabled || element('play-b').disabled);
    }
  }
  assert.equal(element('compare-a').value, '');
  assert.equal(element('compare-b').value, '');
  assert.equal(element('play-a').disabled, true);
  assert.equal(element('play-b').disabled, true);
  assert.equal(messages.length, writes, 'Removing editor entries must not delete saved project files');
  assert.equal(renders, rendered, 'Comparing selections/removing entries must not render audio again');
  console.log('Editor categories, exports, distinct A/B choices, confirmed removal and timeline preservation checks passed.');
})().catch(error => {console.error(error); process.exitCode = 1;});
