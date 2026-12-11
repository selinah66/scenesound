/* Retain short-lived login across reloads in this tab; never a password/key. */
'use strict';
(() => {
  const key = 'scenesound.auth.session.v1';
  let lastId;
  const send = (type, payload = {}) => window.parent.postMessage({isStreamlitMessage: true, type: 'streamlit:' + type, ...payload}, '*');
  window.addEventListener('message', event => {
    if (event.source !== window.parent || event.data?.type !== 'streamlit:render') return;
    const command = event.data.args?.command;
    if (!command || typeof command.id !== 'string' || command.id === lastId) return;
    lastId = command.id;
    const value = {id: command.id};
    try {
      if (command.action === 'read') {
        const saved = window.sessionStorage.getItem(key);
        if (saved && saved.length <= 20000) {
          try { value.record = JSON.parse(saved); }
          catch (_) { window.sessionStorage.removeItem(key); }
        }
      } else if (command.action === 'write') {
        const data = JSON.stringify(command.record);
        if (data.length > 20000) throw new Error('oversized');
        window.sessionStorage.setItem(key, data);
      } else if (command.action === 'clear') {
        window.sessionStorage.removeItem(key);
      } else { throw new Error('unknown command'); }
    } catch (_) { value.error = 'storage_unavailable'; }
    send('setComponentValue', {dataType: 'json', value});
    send('setFrameHeight', {height: 0});
  });
  send('componentReady', {apiVersion: 1});
  send('setFrameHeight', {height: 0});
})();
