(() => {
  const tracks = JSON.parse(document.getElementById('comparison-tracks').textContent);
  const video = document.getElementById('comparison-film');
  const title = document.getElementById('active-label');
  const note = document.getElementById('player-note');
  const buttons = Array.from(document.querySelectorAll('[data-version]'));
  let active = Object.keys(tracks)[0];
  let request = 0;
  let pendingPosition = null;
  function show(label) {
    title.textContent = tracks[label].label;
    buttons.forEach(button => button.setAttribute('aria-pressed', String(button.dataset.version === label)));
  }
  function play() {
    const result = video.play();
    if (result && result.catch) result.catch(() => {
      note.textContent = 'Press the video play button to hear this soundtrack.';
    });
  }
  function select(label) {
    if (!tracks[label]) return;
    if (label === active) { play(); return; }
    const position = pendingPosition !== null ? pendingPosition : (video.ended ? 0 : (Number.isFinite(video.currentTime) ? video.currentTime : 0));
    pendingPosition = position;
    const token = ++request;
    video.pause();
    active = label;
    show(label);
    note.textContent = 'Loading soundtrack ' + label + ' at the same scene position…';
    video.addEventListener('loadedmetadata', () => {
      if (token !== request) return;
      const end = Number.isFinite(video.duration) ? Math.max(0, video.duration - .05) : position;
      video.currentTime = Math.min(position, end);
      pendingPosition = null;
      note.textContent = 'Now playing ' + tracks[label].label + '. Switch A/B to compare this moment.';
      play();
    }, {once: true});
    video.src = tracks[label].src;
    video.load();
  }
  buttons.forEach(button => button.addEventListener('click', () => select(button.dataset.version)));
  video.addEventListener('error', () => {
    note.textContent = 'This browser could not play the preview. Download the video below to watch it locally.';
  });
  // Coordinate with the main studio's audio players without accessing parent DOM.
  video.addEventListener('play', () => window.parent.postMessage('scenesound:comparison-play', '*'));
  window.addEventListener('message', event => {
    if (event.source === window.parent && event.data === 'scenesound:pause') video.pause();
  });
  show(active);
  video.src = tracks[active].src;
  // Initial rendering never starts audio; playback requires the user's action.
})();
