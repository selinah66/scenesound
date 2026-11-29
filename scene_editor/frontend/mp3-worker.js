/* MP3 encoding runs locally. lamejs is distributed alongside its LGPL license. */
importScripts('./vendor/lame.min.js');
self.onmessage = event => {
  try {
    const {channels, sampleRate} = event.data;
    const samples = channels.map(buffer => new Float32Array(buffer));
    const encoder = new lamejs.Mp3Encoder(samples.length, sampleRate, 192);
    const parts = [], size = 1152;
    for (let at = 0; at < samples[0].length; at += size) {
      const frames = samples.map(channel => {
        const pcm = new Int16Array(Math.min(size, channel.length - at));
        for (let i = 0; i < pcm.length; i++) pcm[i] = Math.max(-1, Math.min(1, channel[at+i])) * 32767;
        return pcm;
      });
      const encoded = encoder.encodeBuffer(frames[0], frames[1]);
      if (encoded.length) parts.push(new Uint8Array(encoded));
      if (at % (size * 40) === 0) self.postMessage({type:'progress', value:at/samples[0].length});
    }
    const tail = encoder.flush();
    if (tail.length) parts.push(new Uint8Array(tail));
    self.postMessage({type:'done', blob:new Blob(parts, {type:'audio/mpeg'})});
  } catch (error) {
    self.postMessage({type:'error', message:error.message || 'MP3 encoding failed.'});
  }
};
