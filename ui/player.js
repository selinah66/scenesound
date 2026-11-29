(() => {
  // Delegation survives Streamlit reruns and avoids two demo players talking over each other.
  if (window.sceneSoundDemoBound) return;
  window.sceneSoundDemoBound = true;
  document.addEventListener('play', event => {
    const media = event.target;
    const example = media.closest?.('.st-key-example_panel');
    if (!example || !media.matches('audio, video')) return;
    example.querySelectorAll('audio, video').forEach(other => {
      if (other !== media) other.pause();
    });
  }, true);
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
