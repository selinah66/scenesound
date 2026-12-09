(() => {
  // Delegation survives reruns. Keep uploaded footage, previews, and samples
  // from playing over each other while someone compares the available audio.
  if (window.sceneSoundDemoBound) return;
  window.sceneSoundDemoBound = true;
  document.addEventListener('play', event => {
    const media = event.target;
    const studio = media.closest?.('.stApp');
    if (!studio || !media.matches('audio, video')) return;
    studio.querySelectorAll('audio, video').forEach(other => {
      if (other !== media) other.pause();
    });
    studio.querySelectorAll('iframe').forEach(frame => frame.contentWindow?.postMessage('scenesound:pause', '*'));
  }, true);
  window.addEventListener('message', event => {
    if (event.data !== 'scenesound:comparison-play') return;
    const frames = Array.from(document.querySelectorAll('.stApp iframe'));
    if (!frames.some(frame => frame.contentWindow === event.source)) return;
    document.querySelectorAll('.stApp audio, .stApp video').forEach(media => media.pause());
    frames.filter(frame => frame.contentWindow !== event.source).forEach(frame =>
      frame.contentWindow?.postMessage('scenesound:pause', '*'));
  });
  document.addEventListener('keydown', event => {
    const menu = event.target.closest?.('.mobile-menu');
    if (menu && event.key === 'Escape') {
      menu.open = false;
      menu.querySelector('summary').focus();
    }
  });
  document.addEventListener('click', event => {
    const menu = event.target.closest?.('.mobile-menu');
    if (menu && event.target.closest('a')) menu.open = false;
  });
})();
