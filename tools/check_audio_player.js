/* Exercise the shipped player events, not a copied progress formula. */
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const source = fs.readFileSync(path.join(__dirname, '../audio_player_frontend/player.js'), 'utf8');
function element(extra={}) {
  const events = {};
  return {events, value:500, disabled:false, textContent:'', attrs:{},
    style:{values:{},setProperty(k,v){this.values[k]=v;}},
    addEventListener(k,fn){events[k]=fn;},
    setAttribute(k,v){this.attrs[k]=v;},...extra};
}
const audio=element({duration:10,currentTime:0,paused:true,ended:false,muted:false,
  buffered:{length:1,end(){return 2;}}, // A buffered 20% must never paint played.
  async play(){this.paused=false;this.events.play();},
  pause(){this.paused=true;this.events.pause();}});
const nodes = Object.fromEntries(['play','seek','elapsed','duration','mute','status'].map(id=>[id,element()]));
nodes.audio=audio;
vm.runInNewContext(source, {document:{getElementById:id=>nodes[id]}, console});
assert.equal(nodes.seek.value,0);
assert.equal(nodes.seek.style.values['--played'],'0%');
audio.events.loadedmetadata();
assert.equal(audio.currentTime,0);
assert.equal(nodes.elapsed.textContent,'0:00');
assert.equal(nodes.duration.textContent,'0:10');
audio.currentTime=2;audio.events.timeupdate();
assert.equal(nodes.seek.style.values['--played'],'20%');
assert.equal(nodes.seek.value,200);
// Late metadata updates must not jump back after playback starts.
audio.events.loadedmetadata();assert.equal(audio.currentTime,2);
nodes.seek.value=650;nodes.seek.events.input();
assert.equal(audio.currentTime,6.5);
nodes.seek.events.change();
assert.equal(nodes.seek.style.values['--played'],'65%');
audio.currentTime=10;audio.paused=true;audio.events.ended();
assert.equal(audio.currentTime,0);
assert.equal(nodes.seek.style.values['--played'],'0%');
nodes.mute.events.click();assert.equal(audio.muted,true);
assert.equal(nodes.mute.attrs['aria-pressed'],'true');
(async()=>{
 await nodes.play.events.click(); assert.equal(audio.currentTime,0);
 assert.equal(audio.paused,false);assert.equal(nodes.play.attrs['aria-label'],'Pause soundtrack');
 await nodes.play.events.click();assert.equal(audio.paused,true);
 audio.events.error();assert.equal(nodes.play.disabled,true);
 assert.match(nodes.status.textContent,/could not be played/);
 console.log('Audio first-load zero, buffered/elapsed separation, seek, replay, mute and error checks passed.');
})().catch(error=>{console.error(error);process.exitCode=1;});
