/* Playback and offline mixing adapted from Prototype 1's scene editor. */
"use strict";

window.WorkspaceAudio = (() => {
  const RATE = 44100;
  const Audio = window.AudioContext || window.webkitAudioContext;
  const Offline = window.OfflineAudioContext || window.webkitOfflineAudioContext;
  let context;
  const audio = () => context ??= new Audio({sampleRate: RATE});

  function pcmWav(data, seconds) {
    const view = new DataView(data);
    const word = offset => String.fromCharCode(...new Uint8Array(data, offset, 4));
    if (data.byteLength < 12 || word(0) !== "RIFF" || word(8) !== "WAVE") return null;
    let format, payload;
    for (let offset = 12; offset + 8 <= data.byteLength;) {
      const tag = word(offset), size = view.getUint32(offset + 4, true), first = offset + 8;
      if (first + size > data.byteLength) throw new Error("The WAV is incomplete. Open the audio again.");
      if (tag === "fmt " && size >= 16) format = {code: view.getUint16(first, true), channels: view.getUint16(first + 2, true),
        rate: view.getUint32(first + 4, true), bits: view.getUint16(first + 14, true)};
      if (tag === "data") payload = {first, size};
      offset = first + size + (size % 2);
    }
    if (!format || !payload) throw new Error("This WAV has no complete audio track.");
    if (format.code !== 1 || format.bits !== 16) return null;
    if (format.channels < 1 || format.channels > 8 || format.rate < 8000 || format.rate > 192000) throw new Error("Unsupported WAV format.");
    const frames = Math.min(Math.floor(payload.size / (2 * format.channels)), Math.floor(seconds * format.rate));
    if (!frames) throw new Error("This file contains no playable samples.");
    const buffer = audio().createBuffer(format.channels, frames, format.rate);
    for (let channel = 0; channel < format.channels; channel++) {
      const samples = buffer.getChannelData(channel);
      for (let frame = 0; frame < frames; frame++) samples[frame] = view.getInt16(payload.first + 2 * (frame * format.channels + channel), true) / 32768;
    }
    return buffer;
  }

  async function decode(data, seconds) {
    if (!Audio) throw new Error("Web Audio is unavailable. Try a current Chrome, Edge, Firefox or Safari browser.");
    const pcm = pcmWav(data, seconds);
    if (pcm) return pcm;
    let decoded;
    try { decoded = await audio().decodeAudioData(data); }
    catch (_) { throw new Error("This browser could not read the audio codec. Upload a WAV or let the studio convert the file."); }
    const length = Math.min(decoded.length, Math.round(decoded.sampleRate * seconds));
    if (length < 1) throw new Error("This file has no playable audio.");
    if (decoded.length === length) return decoded;
    const cropped = audio().createBuffer(decoded.numberOfChannels, length, decoded.sampleRate);
    for (let channel = 0; channel < decoded.numberOfChannels; channel++) {
      cropped.copyToChannel(decoded.getChannelData(channel).subarray(0, length), channel);
    }
    return cropped;
  }

  function audible(tracks, track) {
    const solo = tracks.some(item => item.solo && !item.mute);
    return !track.mute && (!solo || track.solo);
  }

  function trimmed(context, input, clip) {
    const start = Math.round(clip.start * input.sampleRate);
    const end = Math.min(input.length, Math.round(clip.end * input.sampleRate));
    const length = Math.max(1, end - start);
    const fadeIn = Math.min(length, Math.round(clip.fadeIn * input.sampleRate));
    const fadeOut = Math.min(length, Math.round(clip.fadeOut * input.sampleRate));
    const result = context.createBuffer(input.numberOfChannels, length, input.sampleRate);
    for (let channel = 0; channel < input.numberOfChannels; channel++) {
      const samples = result.getChannelData(channel);
      samples.set(input.getChannelData(channel).subarray(start, end));
      for (let i = 0; i < fadeIn; i++) samples[i] *= i / Math.max(1, fadeIn - 1);
      for (let i = 0; i < fadeOut; i++) samples[length - 1 - i] *= i / Math.max(1, fadeOut - 1);
    }
    return result;
  }

  function schedule(context, destination, rows, head, at, single) {
    return rows.filter(({clip}) => clip.end > head).map(({track, clip, buffer}) => {
      const source = context.createBufferSource();
      const gain = context.createGain();
      source.buffer = trimmed(context, buffer, clip);
      source.connect(gain).connect(destination);
      gain.gain.value = single || audible(rows.map(row => row.track), track) ? track.volume / 100 : 0;
      const offset = Math.max(0, head - clip.start);
      source.start(at + Math.max(0, clip.start - head), Math.min(source.buffer.duration, offset));
      return {source, gain, track};
    });
  }

  async function render(rows, seconds, single) {
    const context = new Offline(2, Math.max(1, Math.round(seconds * RATE)), RATE);
    const master = single ? context.createGain() : context.createDynamicsCompressor();
    master.connect(context.destination);
    schedule(context, master, rows, single ? rows[0].clip.start : 0, 0, single);
    return toWav(await context.startRendering());
  }

  function toWav(buffer) {
    const channels = Array.from({length: 2}, (_, channel) => buffer.getChannelData(channel));
    const samples = buffer.length * channels.length;
    const bytes = new ArrayBuffer(44 + samples * 2);
    const view = new DataView(bytes);
    const word = (at, value) => Array.from(value).forEach((char, i) => view.setUint8(at + i, char.charCodeAt(0)));
    word(0, "RIFF"); view.setUint32(4, bytes.byteLength - 8, true);
    word(8, "WAVE"); word(12, "fmt "); view.setUint32(16, 16, true);
    view.setUint16(20, 1, true); view.setUint16(22, 2, true);
    view.setUint32(24, RATE, true); view.setUint32(28, RATE * 4, true);
    view.setUint16(32, 4, true); view.setUint16(34, 16, true);
    word(36, "data"); view.setUint32(40, samples * 2, true);
    for (let frame = 0; frame < buffer.length; frame++) {
      for (let channel = 0; channel < 2; channel++) {
        const value = Math.max(-1, Math.min(1, channels[channel][frame]));
        view.setInt16(44 + (frame * 2 + channel) * 2, Math.round(value * 32767), true);
      }
    }
    return new Blob([bytes], {type: "audio/wav"});
  }

  function peaks(buffer, divisions = 48) {
    const samples = buffer.getChannelData(0);
    return Array.from({length: divisions}, (_, index) => {
      const first = Math.floor(samples.length * index / divisions);
      const last = Math.floor(samples.length * (index + 1) / divisions);
      let peak = 0;
      for (let i = first; i < last; i++) peak = Math.max(peak, Math.abs(samples[i]));
      return peak;
    });
  }

  return {audio, decode, audible, schedule, render, peaks};
})();
