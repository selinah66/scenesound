/* Execute the real bridge in separate frame contexts to simulate a reload. */
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync(path.join(__dirname, '../browser_session_frontend/session.js'), 'utf8');
const saved = new Map();
function frame(store, deny=false) {
  const messages = [];
  const listeners = {};
  const parent = {postMessage: message => messages.push(message)};
  const storage = {
    getItem(key) {if (deny) throw Error('denied'); return store.get(key) ?? null;},
    setItem(key, value) {if (deny) throw Error('denied'); store.set(key, value);},
    removeItem(key) {if (deny) throw Error('denied'); store.delete(key);},
  };
  const context = vm.createContext({window: {parent, sessionStorage: storage, addEventListener: (type, fn) => {listeners[type] = fn;}}});
  vm.runInContext(source, context);
  return {messages, render(command, sender=parent) {
    listeners.message({source:sender, data:{type:'streamlit:render', args:{command}}});
    return messages.filter(message => message.type === 'streamlit:setComponentValue').at(-1)?.value;
  }};
}
const record = {schema:1, session:{id_token:'short-lived-fixture', session_token:'revocable-fixture'}, project_id:'p'};
let page = frame(saved);
assert.equal(page.render({id:'write', action:'write', record}).id, 'write');
page = frame(saved); // Brand new frame; same tab's browser storage survives.
assert.equal(page.render({id:'reload',action:'read'}).record.session.id_token, record.session.id_token);
page.render({id:'clear',action:'clear'});
assert.equal(frame(saved).render({id:'after-logout',action:'read'}).record, undefined);
assert.equal(frame(new Map(),true).render({id:'blocked',action:'read'}).error,'storage_unavailable');
const corrupt = new Map([['scenesound.auth.session.v1', '{invalid']]);
assert.equal(frame(corrupt).render({id:'corrupt',action:'read'}).record, undefined);
assert.equal(corrupt.size,0);
page = frame(saved);
const before=page.messages.length;
page.render({id:'forged',action:'write',record},{});
assert.equal(page.messages.length,before);
page.render({id:'once',action:'read'});
const after=page.messages.length;
page.render({id:'once',action:'read'});
assert.equal(page.messages.length,after);
assert.equal(frame(new Map()).render({id:'new-tab',action:'read'}).record,undefined);
console.log('Browser session write/reload/clear, blocked/corrupt storage, message source and deduplication checks passed.');
