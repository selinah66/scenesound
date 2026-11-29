(() => {
 const player = document.querySelector('.player');
 if (!player || player.dataset.bound) return;
 player.dataset.bound = 'true';
 const sequence = player.closest('#example').querySelector('.signal-path');
 if (!matchMedia('(prefers-reduced-motion: reduce)').matches && 'IntersectionObserver' in window) {
   sequence.classList.add('will-play');
   const arrival = new IntersectionObserver(([entry]) => {
     if (entry.isIntersecting) {
       sequence.classList.add('is-playing');
       arrival.disconnect();
     }
   }, {threshold: 0.15});
   arrival.observe(sequence);
 }
 const audio = player.querySelector('audio'), play = player.querySelector('.play');
 const seek = player.querySelector('.seek'), times = player.querySelectorAll('.times span');
 const stamp = s => Math.floor(s/60) + ':' + String(Math.floor(s%60)).padStart(2,'0');
 function update() {
   if (!Number.isFinite(audio.duration)) return;
   seek.value = audio.currentTime / audio.duration * 100;
   player.style.setProperty('--elapsed', seek.value + '%');
   seek.setAttribute('aria-valuetext', stamp(audio.currentTime));
   times[0].textContent = stamp(audio.currentTime);
   times[1].textContent = stamp(audio.duration);
 }
 function state() {
   play.textContent = audio.paused ? '▶' : 'Ⅱ';
   play.setAttribute('aria-label', audio.paused ? 'Play soundtrack' : 'Pause soundtrack');
 }
 play.onclick = async () => {
   if (!audio.paused) return audio.pause();
   try { await audio.play(); } catch { times[1].textContent = 'Playback unavailable'; times[1].setAttribute('role','alert'); }
 };
 audio.onloadedmetadata = audio.ontimeupdate = update;
 audio.onplay = audio.onpause = state;
 seek.oninput = () => { if (Number.isFinite(audio.duration)) audio.currentTime = audio.duration * seek.value/100; };
 update();
 // Streamlit reruns on explicit button actions. Keep busy text accessible and
 // clear the transient state as soon as the rerun finishes.
 const main = document.querySelector('[data-testid="stMain"]');
 if (main && !main.dataset.busyBound) {
   main.dataset.busyBound = 'true';
   function labelFields() {
     const controls = main.querySelector('.st-key-controls');
     const scene = controls?.querySelector('textarea');
     if (scene) {
       const error = controls.querySelector('[data-testid="stAlertContentError"]');
       if (!scene.value.trim() && error) {
         error.id = 'scene-validation';
         scene.setAttribute('aria-invalid','true');
         scene.setAttribute('aria-describedby',error.id);
       } else if (scene.getAttribute('aria-describedby') === 'scene-validation') {
         scene.removeAttribute('aria-invalid');
         scene.removeAttribute('aria-describedby');
       }
     }
     const drop = main.querySelector('[data-testid="stFileUploaderDropzone"]');
     if (drop && drop.getAttribute('role') === 'presentation') drop.setAttribute('role','group');
   }
   labelFields();
   new MutationObserver(labelFields).observe(main,{childList:true,subtree:true});
   main.addEventListener('click', event => {
     const button = event.target.closest('.stButton button');
     if (!button || button.disabled) return;
     button.setAttribute('aria-busy','true');
     const observer = new MutationObserver(() => {
       if (!button.isConnected || !main.querySelector('[data-stale="true"]')) {
         button.removeAttribute('aria-busy');
         observer.disconnect();
       }
     });
     observer.observe(main,{childList:true,attributes:true,subtree:true});
   });
 }
 const menu = document.querySelector('.mobile-menu');
 if (menu) {
   menu.onkeydown = event => { if(event.key === 'Escape'){menu.open=false;menu.querySelector('summary').focus();} };
   menu.onclick = event => { if(event.target.closest('a')) menu.open=false; };
 }
})();
