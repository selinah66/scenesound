/* Playback progress represents currentTime only, never buffered/downloaded data. */
(() => {
  'use strict';
  const audio = document.getElementById('audio');
  const play = document.getElementById('play');
  const seek = document.getElementById('seek');
  const elapsed = document.getElementById('elapsed');
  const duration = document.getElementById('duration');
  const mute = document.getElementById('mute');
  const status = document.getElementById('status');
  let initial = true;
  let dragging = false;
  const time = n => {
    n = Math.max(0, Math.floor(Number.isFinite(n) ? n : 0));
    return `${Math.floor(n / 60)}:${String(n % 60).padStart(2, '0')}`;
  };
  const length = () => Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : 0;
  function paint(position = audio.currentTime) {
    const end = length();
    const at = Math.min(end, Math.max(0, Number.isFinite(position) ? position : 0));
    seek.value = end ? at / end * 1000 : 0;
    seek.style.setProperty('--played', `${end ? at / end * 100 : 0}%`);
    seek.setAttribute('aria-valuetext', `${time(at)} of ${time(end)}`);
    elapsed.textContent = time(at);
    duration.textContent = time(end);
  }
  const paused = () => {
    play.textContent = audio.paused ? '▶' : 'Ⅱ';
    play.setAttribute('aria-label', audio.paused ? 'Play soundtrack' : 'Pause soundtrack');
  };
  // Set both the input and the media position; avoid the range's browser default.
  paint(0);
  audio.addEventListener('loadedmetadata', () => {
    if (initial) { audio.currentTime = 0; initial = false; }
    seek.disabled = !length();
    play.disabled = !length();
    paint();
  });
  audio.addEventListener('durationchange', () => { if (!initial) paint(); });
  audio.addEventListener('timeupdate', () => { if (!dragging) paint(); });
  audio.addEventListener('seeked', () => paint());
  audio.addEventListener('play', paused);
  audio.addEventListener('pause', paused);
  audio.addEventListener('ended', () => { audio.currentTime = 0; paint(0); paused(); });
  audio.addEventListener('error', () => {
    play.disabled = true; seek.disabled = true;
    status.textContent = 'This audio could not be played. Download it or reopen the soundtrack.';
  });
  play.addEventListener('click', async () => {
    if (!audio.paused) { audio.pause(); return; }
    try {
      if (audio.ended || audio.currentTime >= length()) audio.currentTime = 0;
      status.textContent = '';
      await audio.play();
    } catch (_) { status.textContent = 'Playback could not start. Try Play again.'; }
  });
  seek.addEventListener('input', () => {
    dragging = true;
    const at = length() * Number(seek.value) / 1000;
    audio.currentTime = at; paint(at);
  });
  seek.addEventListener('change', () => { dragging = false; paint(); });
  seek.addEventListener('blur', () => { dragging = false; paint(); });
  mute.addEventListener('click', () => {
    audio.muted = !audio.muted;
    mute.textContent = audio.muted ? 'Unmute' : 'Mute';
    mute.setAttribute('aria-pressed', String(audio.muted));
  });
})();
