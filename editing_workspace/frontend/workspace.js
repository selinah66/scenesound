/* Prototype 1's monitor, take library, track inspector and timeline. */
"use strict";

(() => {
  const $ = id => document.getElementById(id);
  const A = window.WorkspaceAudio;
  const escape = value => String(value ?? "").replace(/[&<>"']/g, char => (
    {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[char]
  ));
  const uid = () => crypto.randomUUID();
  const copy = value => structuredClone(value);
  const clamp = (n, min, max) => Math.min(max, Math.max(min, n));
  const maxTracks = 8;
  const maxTakes = 30;
  const maxMixes = 12;
  const bins = new Map(Object.entries({
    unsorted: "Unsorted", calm: "Calm", tense: "Tense",
    melancholic: "Melancholic", joyful: "Joyful", urgent: "Urgent",
  }));
  const sources = new Map();
  const takes = new Map();
  const removedTakes = new Set();
  const mixes = new Map();
  const requests = new Map();
  const media = new Map();
  let tracks = [];
  let original, config, picture, selected, parentVersion, playing, nameAction, targetTrack;
  let filter = "all";
  let inspector = "clip";
  let head = 0;
  let frame;
  let intent = 0;
  let lastHeight = 0;
  let seeded = false;
  let libraryLoaded = false;
  let savedLibrary = {assignments: {}, names: {}};
  let exportUrl;
  let exportFilename = "";
  let exportNameDefault = "scenesound_mix";
  let categoryWasChosen = false;
  let pendingRemoval;
  const categoryIds = ["category-ambience", "category-foley", "category-music"];
  const comparisons = {a: "", b: ""};
  let queuedRequest = Promise.resolve();
  const video = $("scene-video");

  const notice = message => {$("notice").textContent = message;};
  const selection = () => tracks.find(track => track.id === selected);
  const allTracks = () => original ? [original, ...tracks] : tracks;
  const total = () => Math.max(
    1, picture?.seconds || 0, ...allTracks().map(track => sources.get(track.clip.source).seconds),
  );
  const time = seconds => {
    const tenths = Math.round(seconds * 10);
    return String(Math.floor(tenths / 600)).padStart(2, "0") + ":" +
      ((tenths % 600) / 10).toFixed(1).padStart(4, "0");
  };
  const post = (type, data = {}) => window.parent.postMessage(
    {isStreamlitMessage: true, type: "streamlit:" + type, ...data}, "*",
  );

  function mediaUrl(url) {
    // The component lives two levels below the Streamlit app's base path.
    return url.startsWith("/media/") ? new URL("../.." + url, document.baseURI).href : url;
  }

  function simplifySelect(select, onlyCurrent = false) {
    // A sole valid choice is shown as readable text, not an inactive dropdown.
    let choices = [...select.options].filter(option => !option.disabled && !option.hidden);
    if (choices.length === 1) select.value = choices[0].value;
    if (onlyCurrent) choices = choices.filter(option => option.value === select.value);
    const labels = [...(select.labels || [])];
    const hidden = choices.length < 2;
    select.hidden = hidden;
    labels.forEach(label => {label.hidden = hidden;});
    let summary = $(select.id + "-single-choice");
    if (!summary) {
      summary = document.createElement("p");
      summary.id = select.id + "-single-choice";
      summary.className = "help";
      select.insertAdjacentElement("afterend", summary);
    }
    const current = choices.find(option => option.value === select.value);
    const name = labels[0]?.textContent.trim();
    summary.textContent = current ? (name ? name + ": " : "") + current.textContent : "";
    summary.hidden = !hidden || !current;
  }

  function resize() {
    const height = Math.ceil(document.querySelector(".workspace").getBoundingClientRect().height) + 4;
    if (height !== lastHeight) {
      post("setFrameHeight", {height});
      lastHeight = height;
    }
  }

  function request(action, payload) {
    const next = queuedRequest.then(() => new Promise((resolve, reject) => {
      const id = uid();
      const timeout = setTimeout(() => {
        requests.delete(id);
        reject(new Error("The workspace did not receive a response. Try again."));
      }, 195000);
      requests.set(id, {resolve, reject, timeout});
      post("setComponentValue", {dataType: "json", value: {id, action, ...payload}});
    }));
    queuedRequest = next.catch(() => {});
    return next;
  }

  async function sourceFor(record, file) {
    if (sources.has(record.id)) return sources.get(record.id);
    if (sources.size >= maxTakes) throw new Error("This workspace has reached its audio source limit.");
    const response = file ? null : await fetch(record.url);
    if (response && !response.ok) throw new Error("This source could not be loaded. Open it again from the project.");
    const type = response?.headers.get("content-type") || "";
    if (type.includes("text/html")) throw new Error("The source link expired. Open the audio again from your project.");
    const bytes = file ? await file.arrayBuffer() : await response.arrayBuffer();
    let buffer;
    try {
      buffer = await A.decode(bytes.slice(0), config.maxSeconds);
    } catch (error) {
      if (!file) throw error;
      notice("Preparing a browser-compatible WAV…");
      const converted = await request("decode", {audio: await blobBase64(new Blob([bytes]))});
      const wave = await (await fetch(converted.audio)).arrayBuffer();
      buffer = await A.decode(wave, config.maxSeconds);
    }
    const source = {...record, buffer, seconds: buffer.duration, peaks: A.peaks(buffer)};
    sources.set(record.id, source);
    return source;
  }

  const defaultClip = source => ({source: source.id, start: 0, end: source.seconds, fadeIn: 0, fadeOut: 0});
  const binFor = value => [...bins].find(([, name]) => name.toLowerCase() === String(value).toLowerCase())?.[0] || "unsorted";

  function storeTake(track, clip, name, bin, libraryKey = null) {
    if ([...takes.keys()].filter(id => !removedTakes.has(id)).length >= maxTakes) {
      throw new Error("This workspace has reached its saved take limit. Remove an unused take first.");
    }
    const take = {id: uid(), track: track.id, kind: track.kind, name, bin, libraryKey, clip: copy(clip)};
    takes.set(take.id, take);
    track.take = take.id;
    track.clip = copy(clip);
    return take;
  }

  function addAudio(source, name, kind, toTrack, libraryKey = null) {
    if (!toTrack && tracks.length >= maxTracks) throw new Error("Use up to eight soundtrack tracks.");
    const track = toTrack || {id: uid(), name, kind, volume: 100, mute: false, solo: false};
    const bin = savedLibrary.assignments[libraryKey];
    storeTake(track, defaultClip(source), savedLibrary.names[libraryKey] || name,
      bins.has(bin) ? bin : binFor(source.mood), libraryKey);
    if (!toTrack) tracks.push(track);
    selected = track.id;
  }

  async function update(configUpdate) {
    config = configUpdate;
    if (!libraryLoaded) {
      libraryLoaded = true;
      const library = config.library || {};
      if (Array.isArray(library.bins) && library.bins.length) {
        bins.clear();
        for (const [id, name] of library.bins) bins.set(id, name);
      }
      savedLibrary = {assignments: {...(library.assignments || {})}, names: {...(library.names || {})}};
    }
    // The common app frame keeps this component mounted between pages. Pause
    // hidden playback while retaining all tracks, takes and unsaved edits.
    if (config.active === false) { stop(); clearExportPlayback(); }
    $("project-name").textContent = config.title;
    for (const record of config.audio) media.set(record.id, record);
    if (config.picture?.id !== picture?.id) {
      stop(true);
      picture = config.picture;
      original = null;
      if (picture) video.src = mediaUrl(picture.url);
      else video.removeAttribute("src");
      video.hidden = !picture;
      $("empty-video").hidden = Boolean(picture);
      $("video-name").textContent = picture?.name || "";
      if (picture?.original) {
        try {
          const sound = await sourceFor(picture.original);
          original = {id: "original", name: "Original audio", kind: "Source from footage",
            volume: 100, mute: false, solo: false, clip: defaultClip(sound)};
        } catch (_) {
          notice("The footage is available. Its audio could not be decoded.");
        }
      }
    }
    if (!seeded && media.size) {
      seeded = true;
      for (const record of [...media.values()].filter(item => item.seed).slice(0, maxTracks)) {
        try {
          const source = await sourceFor(record);
          addAudio(source, record.name, record.kind, null, String(record.version || record.id));
        } catch (error) {
          notice(error.message);
        }
      }
      selected = tracks[0]?.id;
    }
    if ($("notice").textContent === "Opening workspace…") {
      notice(config.demo ? "Demo audio · edit and compare without generation credits." :
        "Select a clip to edit it. Saving a take keeps the previous take available.");
    }
    draw();
  }

  function options(id) {
    return [...bins].map(([key, label]) => (
      `<option value="${key}" ${id === key ? "selected" : ""}>${escape(label)}</option>`
    )).join("");
  }

  function drawLibrary() {
    const items = [...takes.values()].filter(take => !removedTakes.has(take.id)).concat([...mixes.values()]).reverse();
    const bin = (id, name) => {
      const count = id === "all" ? items.length : items.filter(item => item.bin === id).length;
      return `<div class="bin-row"><button class="bin" data-bin="${id}" aria-pressed="${filter === id}"><span>${escape(name)}</span><span>${count}</span></button>` +
        (id === "all" ? "" : `<button class="icon" data-bin-rename="${id}" aria-label="Rename ${escape(name)} mood bin">✎</button>`) + "</div>";
    };
    $("bins").innerHTML = bin("all", "All moods") + [...bins].map(([id, name]) => bin(id, name)).join("");
    const visible = items.filter(item => filter === "all" || item.bin === filter);
    $("asset-count").textContent = visible.length;
    $("asset-list").innerHTML = visible.map(item => {
      const isMix = mixes.has(item.id);
      const seconds = isMix ? item.duration : item.clip.end - item.clip.start;
      const details = isMix ? "Full mix" : item.kind;
      const storage = isMix && item.saved ? " · Saved to project" : item.libraryKey ? "" : " · This visit";
      const actions = isMix
        ? `<button class="text-button" data-compare="${item.id}">Add to comparison</button>`
        : "";
      return `<article class="asset"><h3>${escape(item.name)}</h3><p class="help">${escape(details)} · ${seconds.toFixed(1)}s${storage}</p>
        <div class="actions"><button class="text-button" data-use="${item.id}">${isMix ? "Open mix" : "Use in mix"}</button>
        <button class="text-button" data-rename="${item.id}">Rename</button>${actions}
        <button class="text-button remove-version" data-remove="${item.id}">Remove from editor</button></div>
        <select data-file="${item.id}" aria-label="Move ${escape(item.name)} to mood bin">${options(item.bin)}</select></article>`;
    }).join("") || '<p class="help">No takes or mixes in this bin yet.</p>';
  }

  function waveform(clip, full = false) {
    const source = sources.get(clip.source);
    const values = source.peaks.map((peak, i, array) => ({peak, at: (i + .5) * source.seconds / array.length}));
    const bars = full ? values : values.filter(bar => bar.at >= clip.start && bar.at <= clip.end);
    return '<div class="wave" aria-hidden="true">' + bars.map(({peak, at}) =>
      `<i class="${(at < clip.start || at > clip.end) ? "outside" : ""}" style="height:${12 + peak * 85}%"></i>`,
    ).join("") + "</div>";
  }

  function clipStyle(clip, length) {
    return `left:${100 * clip.start / length}%;width:${100 * (clip.end - clip.start) / length}%`;
  }

  function drawTimeline() {
    const length = total();
    const rows = allTracks();
    $("ruler").innerHTML = Array.from({length: 7}, (_, i) =>
      `<span style="left:${i * 100 / 6}%">${time(i * length / 6)}</span>`,
    ).join("");
    let html = "";
    if (picture) {
      const width = 100 * picture.seconds / length;
      html = `<div class="timeline-row"><div class="track-controls"><div class="track-select">Original footage<small>${picture.seconds.toFixed(1)}s · video</small></div></div>
        <div class="lane"><div class="clip video-clip" style="width:${width}%"><span class="clip-label">${escape(picture.name)}</span></div></div></div>`;
    }
    for (const track of rows) {
      const active = track.id === selected;
      const muted = !A.audible(rows, track);
      const {clip} = track;
      const name = escape(track.name);
      const title = escape(takes.get(track.take)?.name || track.name);
      const button = track === original ? `<div class="track-select">${name}<small>Source from footage</small></div>`
        : `<button class="track-select" data-select="${track.id}">${name}<small>${escape(track.kind)}</small></button>`;
      const handles = active
        ? '<button class="trim-handle start" data-edge="start" aria-label="Trim start handle"></button><button class="trim-handle end" data-edge="end" aria-label="Trim end handle"></button>'
        : "";
      html += `<div class="timeline-row ${active ? "selected-row" : ""}" data-track="${track.id}">
        <div class="track-controls">${button}
          <button class="mix-toggle" data-mix="mute" aria-label="Mute ${name}" aria-pressed="${track.mute}">M</button>
          <button class="mix-toggle" data-mix="solo" aria-label="Solo ${name}" aria-pressed="${track.solo}">S</button>
          <label class="gain-control"><span class="sr-only">Volume ${name}</span><input type="range" min="0" max="100" value="${track.volume}" data-volume><output>${track.volume}%</output></label>
        </div><div class="lane"><div class="clip ${active ? "active" : ""} ${muted ? "muted" : ""}"
          data-clip data-kind="${escape(track.kind)}" style="${clipStyle(clip, length)}">
          <span class="clip-label">${title} · ${(clip.end - clip.start).toFixed(1)}s</span>${waveform(clip)}${handles}</div>
        </div></div>`;
    }
    $("timeline-tracks").innerHTML = html;
    $("timeline-status").textContent = `${tracks.length} soundtrack track${tracks.length === 1 ? "" : "s"} · ${length.toFixed(1)} s timeline`;
    $("original-status").textContent = original
      ? `Original audio · ${A.audible(rows, original) ? "on" : "muted"}`
      : "No original audio";
    $("play-mix").disabled = !rows.length;
    updateHead();
  }

  function drawInspector() {
    const track = selection();
    $("track-fields").hidden = !track;
    $("empty-track").hidden = Boolean(track);
    $("remove-track").disabled = !track;
    if (!track) return;
    const {clip} = track;
    const source = sources.get(clip.source);
    $("track-name").value = track.name;
    $("track-category").textContent = track.kind;
    $("clip-waveform").innerHTML = waveform(clip, true);
    $("trim-in").max = source.seconds;
    $("trim-out").max = source.seconds;
    $("trim-in").value = clip.start.toFixed(2);
    $("trim-out").value = clip.end.toFixed(2);
    for (const [id, field] of [["fade-in", "fadeIn"], ["fade-out", "fadeOut"]]) {
      $(id).max = clip.end - clip.start;
      $(id).value = clip[field];
      $(id + "-value").value = clip[field].toFixed(2) + " s";
    }
    const choices = [...takes.values()].filter(item => item.track === track.id);
    $("take-count").textContent = choices.length;
    $("move-bin").innerHTML = options(takes.get(track.take).bin);
    simplifySelect($("move-bin"));
    $("take-history").innerHTML = choices.reverse().map(item =>
      `<button class="button" data-take="${item.id}" aria-pressed="${item.id === track.take}">${escape(item.name)} · ${escape(bins.get(item.bin))}</button>`,
    ).join("");
    for (const id of ["clip", "takes"]) {
      $(`tab-${id}`).setAttribute("aria-selected", String(inspector === id));
      $(`${id}-panel`).hidden = inspector !== id;
    }
  }

  function draw() {
    drawLibrary();
    drawTimeline();
    drawInspector();
    drawComparison();
    const empty = !allTracks().length;
    $("save-mix").disabled = empty;
    $("export-mix").disabled = empty;
    resize();
  }

  function drawComparison() {
    const candidates = [...mixes.values()].filter(mix => mix.picture === picture?.id);
    for (const slot of ["a", "b"]) {
      if (!candidates.some(mix => mix.id === comparisons[slot])) comparisons[slot] = "";
    }
    if (comparisons.a === comparisons.b) comparisons.b = "";
    for (const slot of ["a", "b"]) {
      const other = slot === "a" ? "b" : "a";
      if (!comparisons[slot]) {
        comparisons[slot] = candidates.find(mix => mix.id !== comparisons[other])?.id || "";
      }
    }
    for (const slot of ["a", "b"]) {
      const other = slot === "a" ? "b" : "a";
      const available = candidates.filter(mix => mix.id !== comparisons[other]);
      const select = $("compare-" + slot);
      select.innerHTML = '<option value="">Choose completed version</option>' + available.map(mix =>
        `<option value="${mix.id}">${escape(mix.name)} · ${escape(bins.get(mix.bin))}</option>`).join("");
      select.value = comparisons[slot];
      select.disabled = !available.length;
      $("play-" + slot).disabled = !comparisons[slot];
      $("play-" + slot).setAttribute("aria-pressed", String(Boolean(playing?.mixId) && playing.mixId === comparisons[slot]));
    }
    $("ab-status").textContent = playing?.mixId
      ? `Listening to ${mixes.get(playing.mixId).name}. Switch A/B to compare this moment.`
      : candidates.length < 2 ? "Create two different versions to compare their trims, fades and layers." : "Ready. A/B plays saved snapshots; the main Play button plays your current timeline.";
  }

  for (const slot of ["a", "b"]) {
    $("compare-" + slot).onchange = event => {
      const chosen = event.target.value;
      const other = slot === "a" ? "b" : "a";
      if (chosen && (chosen === comparisons[other] || !mixes.has(chosen)
          || mixes.get(chosen).picture !== picture?.id)) {
        notice("Choose a different completed version for A and B.");
        drawComparison();
        return;
      }
      stop();
      comparisons[slot] = chosen;
      drawComparison();
    };
    $("play-" + slot).onclick = () => void play(false, comparisons[slot]);
  }

  function showRemoval(id) {
    const item = takes.get(id) || mixes.get(id);
    if (!item) return;
    pendingRemoval = id;
    $("remove-version-name").textContent = `Remove "${item.name}" from the editor list?`;
    openDialog($("remove-dialog"));
  }

  function removeVersion(id) {
    if (!takes.has(id) && !mixes.has(id)) return;
    stop();
    if (mixes.has(id)) mixes.delete(id);
    else removedTakes.add(id);
    // Keep take records needed by the current timeline and saved mix snapshots.
    // Removing a sidebar entry must not discard edits or break Open mix later.
    const retained = new Set(tracks.map(track => track.take));
    for (const mix of mixes.values()) {
      for (const track of mix.tracks) retained.add(track.take);
    }
    for (const take of removedTakes) {
      if (!retained.has(take)) { takes.delete(take); removedTakes.delete(take); }
    }
    const usedSources = new Set([...takes.values()].map(take => take.clip.source));
    for (const track of allTracks()) usedSources.add(track.clip.source);
    for (const mix of mixes.values()) {
      for (const track of [mix.original, ...mix.tracks].filter(Boolean)) usedSources.add(track.clip.source);
    }
    for (const source of sources.keys()) if (!usedSources.has(source)) sources.delete(source);
    draw();
    notice("Removed from this editor list. Your timeline and saved project files are unchanged.");
  }

  function useTake(take) {
    stop();
    let track = tracks.find(item => item.id === take.track);
    if (!track) {
      if (tracks.length >= maxTracks) throw new Error("Remove a track before restoring another.");
      track = {id: take.track, name: take.name, kind: take.kind, volume: 100, mute: false, solo: false};
      tracks.push(track);
    }
    track.take = take.id;
    track.clip = copy(take.clip);
    selected = track.id;
    draw();
  }

  function setTrim(edge, value) {
    const track = selection();
    if (!track || !Number.isFinite(value)) return;
    const clip = track.clip;
    const limit = sources.get(clip.source).seconds;
    const minimum = Math.min(.05, limit);
    const snapped = Math.round(value * 100) / 100;
    if (edge === "start") clip.start = clamp(snapped, 0, clip.end - minimum);
    else clip.end = clamp(snapped, clip.start + minimum, limit);
    clip.fadeIn = Math.min(clip.fadeIn, clip.end - clip.start);
    clip.fadeOut = Math.min(clip.fadeOut, clip.end - clip.start);
  }

  function selectTrack(id) {
    if (id === "original" || selected === id) return;
    selected = id;
    draw();
  }

  function updateHead() {
    const length = playing?.limit || total();
    $("seek").max = length;
    $("seek").value = head;
    $("clock").value = time(head) + " / " + time(length);
    $("playhead").style.left = (100 * head / length) + "%";
  }

  function seek(position) {
    const restart = playing && !playing.single;
    const mixId = playing?.mixId;
    const limit = playing?.limit || total();
    stop();
    head = clamp(position, 0, limit);
    if (picture && Number.isFinite(video.duration)) video.currentTime = Math.min(head, video.duration);
    updateHead();
    if (restart) void play(false, mixId);
  }

  function stop(reset = false, cancel = true) {
    if (cancel) intent++;
    cancelAnimationFrame(frame);
    if (playing) {
      for (const node of playing.nodes) {
        node.source.stop();
        node.source.disconnect();
        node.gain.disconnect();
      }
      playing.master.disconnect();
    }
    playing = null;
    video.pause();
    if (reset) {
      head = 0;
      if (picture && Number.isFinite(video.duration)) video.currentTime = 0;
    }
    $("play-mix").textContent = "▶";
    $("play-mix").setAttribute("aria-label", "Play mix");
    updateHead();
    drawComparison();
  }

  const rowsFor = list => list.map(track => ({track, clip: track.clip, buffer: sources.get(track.clip.source).buffer}));

  async function play(single, mixId = null) {
    const switching = Boolean(playing);
    stop();
    const ticket = intent;
    try {
      const track = selection();
      const mix = mixId ? mixes.get(mixId) : null;
      if (mixId && (!mix || mix.picture !== picture?.id)) return;
      const rows = rowsFor(mix ? [mix.original, ...mix.tracks].filter(Boolean) : single ? [track] : allTracks());
      if (!rows.length) return;
      const context = A.audio();
      await context.resume();
      if (ticket !== intent) return;
      if (single) head = track.clip.start;
      const limit = single ? track.clip.end : mix?.duration || total();
      if (!single && head >= limit - .02) head = mixId && switching ? Math.max(0, limit - .05) : 0;
      clearExportPlayback();
      window.parent.postMessage("scenesound:comparison-play", "*");
      if (!single && picture && head < picture.seconds) {
        video.currentTime = head;
        await video.play();
        if (ticket !== intent) { video.pause(); return; }
      }
      const master = single ? context.createGain() : context.createDynamicsCompressor();
      master.connect(context.destination);
      const at = context.currentTime + .025;
      const origin = head;
      const nodes = A.schedule(context, master, rows, head, at, single);
      playing = {nodes, master, single, mixId, limit};
      drawComparison();
      $("play-mix").textContent = "Ⅱ";
      $("play-mix").setAttribute("aria-label", "Pause mix");
      const tick = () => {
        head = Math.min(limit, origin + Math.max(0, context.currentTime - at));
        updateHead();
        if (head >= limit) stop(false, false);
        else frame = requestAnimationFrame(tick);
      };
      tick();
    } catch (_) {
      stop();
      notice("Playback could not start. Check the footage or choose another audio source.");
    }
  }

  function levels() {
    if (!playing || playing.mixId) return;
    for (const {track, gain} of playing.nodes) {
      const volume = playing.single || A.audible(allTracks(), track) ? track.volume / 100 : 0;
      gain.gain.setTargetAtTime(volume, A.audio().currentTime, .02);
    }
  }

  function positionDialog(dialog) {
    // Keep the modal in the visible part of the component when the host page is scrolled.
    let frame;
    try { frame = window.frameElement; } catch (_) { return; }
    if (!frame) return;
    const {top, bottom} = frame.getBoundingClientRect();
    const first = Math.max(0, -top);
    const last = Math.min(bottom, window.parent.innerHeight) - top;
    if (last <= first + 80) return;
    dialog.style.margin = "0 auto";
    dialog.style.maxHeight = Math.max(80, last - first - 16) + "px";
    dialog.style.top = Math.max(first + 8, first + (last - first - dialog.offsetHeight) / 2) + "px";
  }

  function openDialog(dialog) {
    dialog.showModal();
    positionDialog(dialog);
  }
  const positionOpenDialogs = () => {
    for (const dialog of document.querySelectorAll("dialog[open]")) positionDialog(dialog);
  };
  const dialogObserver = new ResizeObserver(positionOpenDialogs);
  for (const form of document.querySelectorAll("dialog form")) dialogObserver.observe(form);
  // Same-origin Streamlit embeds can keep dialogs within the host's visible area.
  try { window.parent.addEventListener("scroll", positionOpenDialogs, true); } catch (_) {}
  window.addEventListener("resize", positionOpenDialogs);

  function showName(title, label, bin, apply, actionLabel = "Apply name") {
    nameAction = apply;
    $("name-submit").textContent = actionLabel;
    $("name-submit").setAttribute("aria-label", actionLabel);
    $("name-title").textContent = title;
    $("edit-name").value = label || "";
    $("name-bin-field").hidden = bin == null;
    $("name-bin").innerHTML = options(bin);
    simplifySelect($("name-bin"));
    $("name-error").textContent = "";
    openDialog($("name-dialog"));
    $("edit-name").focus();
    $("edit-name").select();
  }

  function binDialog(id) {
    showName(id ? "Rename mood bin" : "Create mood bin", bins.get(id), null, name => {
      if ([...bins].some(([key, label]) => key !== id && label.toLowerCase() === name.toLowerCase())) {
        throw new Error("Choose a different name. A bin already uses this name.");
      }
      if (!id && bins.size >= 24) throw new Error("This workspace can hold up to 24 mood bins.");
      bins.set(id || uid(), name.slice(0, 48));
      return persistLibrary();
    }, id ? "Apply name" : "Create mood bin");
  }

  async function persistLibrary() {
    const assignments = {...savedLibrary.assignments};
    const names = {...savedLibrary.names};
    for (const take of takes.values()) {
      if (!take.libraryKey) continue;
      assignments[take.libraryKey] = take.bin;
      names[take.libraryKey] = take.name;
    }
    for (const mix of mixes.values()) {
      if (!mix.saved) continue;
      assignments[mix.id] = mix.bin;
      names[mix.id] = mix.name;
    }
    const library = {bins: [...bins], assignments, names};
    notice("Saving mood bins and version labels…");
    const result = await request("library", {library});
    savedLibrary = {assignments, names};
    notice(result.message);
  }

  async function persistItemLabels(item) {
    if (item.libraryKey || item.saved) await persistLibrary();
    else notice("Take and mix labels for unfinished work stay in this visit.");
  }

  async function blobBase64(blob) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result.split(",")[1]);
      reader.onerror = () => reject(new Error("The edited mix could not be read."));
      reader.readAsDataURL(blob);
    });
  }

  async function saveMix(name, bin) {
    if (mixes.size >= maxMixes) throw new Error("This workspace can hold up to 12 mixes.");
    stop();
    const savedTracks = copy(tracks);
    const savedOriginal = copy(original);
    const duration = total();
    const blob = await A.render(rowsFor([savedOriginal, ...savedTracks].filter(Boolean)), duration, false);
    const source = savedTracks.map(track => sources.get(track.clip.source)).find(item => item.version);
    const mix = {id: uid(), name, bin, tracks: savedTracks, original: savedOriginal, duration, blob,
      picture: picture?.id, parent: parentVersion || source?.version, prompt: source?.prompt || ""};
    mixes.set(mix.id, mix);
    const result = await request("stash", {wav: await blobBase64(blob), name, version: mix.id,
      parent: mix.parent, mood: bins.get(bin), prompt: mix.prompt});
    mix.saved = Boolean(result.saved);
    draw();
    notice(result.message);
  }

  function useMix(mix) {
    if (mix.picture !== picture?.id) throw new Error("Open this version’s original footage before restoring it.");
    stop(true);
    tracks = copy(mix.tracks);
    original = copy(mix.original);
    selected = tracks[0]?.id;
    parentVersion = mix.id;
    draw();
    notice(`Opened "${mix.name}". Create a new version to save further edits.`);
  }

  async function handoff(mix, action, button) {
    button.disabled = true;
    try {
      notice(action === "compare" ? "Sending edited mix to comparison…" : "Saving edited WAV to this project…");
      const result = await request(action, {
        wav: await blobBase64(mix.blob), name: mix.name, version: mix.id,
        parent: mix.parent, mood: bins.get(mix.bin), prompt: mix.prompt,
      });
      if (result.saved) { mix.saved = true; draw(); }
      notice(result.message);
    } catch (error) { notice(error.message); }
    finally {button.disabled = false;}
  }

  function addDialog(track) {
    targetTrack = track;
    categoryWasChosen = false;
    $("add-title").textContent = track ? "Add take to " + track.name : "Add audio layer";
    const candidates = [...media.values()].map(source => `<option value="${escape(source.id)}">${escape(source.name)}</option>`);
    $("add-source").innerHTML = candidates.join("") + '<option value="upload">Upload an audio file</option>';
    simplifySelect($("add-source"));
    $("add-name").value = "";
    $("audio-file").value = "";
    $("category-field").hidden = Boolean(track);
    $("add-error").textContent = "";
    updateAdd();
    openDialog($("add-dialog"));
  }

  function updateAdd() {
    const option = $("add-source").value;
    $("upload-field").hidden = option !== "upload";
    const record = media.get(option);
    if (!targetTrack && !categoryWasChosen) {
      const suggested = categoryIds.some(id => $(id).value === record?.kind) ? record.kind : "Music";
      for (const id of categoryIds) $(id).checked = $(id).value === suggested;
    }
  }

  function clearExportPlayback(reset = false) {
    for (const id of ["export-audio", "export-video"]) {
      $(id).pause();
      if (reset) { $(id).removeAttribute("src"); $(id).load(); $(id).hidden = true; }
    }
    if (reset) $("export-ready").hidden = true;
  }

  function updateExport() {
    clearExportPlayback(true);
    const format = $("format").value;
    exportFilename = "";
    const enabled = format !== "mp4" || picture;
    if (format === "mp4" || !selection()) $("scope").value = "mix";
    $("scope").disabled = format === "mp4" || !selection();
    const defaultName = "scenesound_" + $("scope").value;
    if (!$("export-name").value.trim() || $("export-name").value === exportNameDefault) {
      $("export-name").value = defaultName;
    }
    exportNameDefault = defaultName;
    $("export-name-label").textContent = `File name (.${format})`;
    simplifySelect($("scope"), $("scope").disabled);
    $("export-note").textContent = !enabled ? "Upload footage before exporting MP4." : (
      format === "mp4" ? "MP4 combines the video with the audible mix." :
        $("scope").value === "clip" ? "The selected clip includes its trim, fades, and volume." :
          "The mix includes audible tracks with their trims, fades, and volume."
    );
    $("start-export").disabled = !enabled;
    $("export-error").textContent = "";
    $("export-link").hidden = true;
  }

  function updateDownloadName() {
    if (!exportFilename) return;
    const extension = exportFilename.slice(exportFilename.lastIndexOf(".")).toLowerCase();
    let name = $("export-name").value.trim();
    const suffix = /\.(mp3|wav|m4a|mp4|ogg|flac|zip|txt|json|csv|pdf)$/i;
    while (suffix.test(name)) name = name.replace(suffix, "").trimEnd();
    name = name.replace(/[\x00-\x1f\x7f<>:"/\\|?*]/g, "_").replace(/^[ .]+|[ .]+$/g, "")
      .slice(0, 100).replace(/[ .]+$/g, "") || "scenesound";
    if (/^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(\..*)?$/i.test(name)) name = "_" + name;
    $("export-link").download = name + extension;
  }

  function download(url, filename) {
    const source = mediaUrl(url);
    $("export-link").href = source;
    exportFilename = filename;
    updateDownloadName();
    $("export-link").textContent = "Download " + filename.split(".").pop().toUpperCase();
    $("export-link").hidden = false;
    const player = $(filename.endsWith(".mp4") ? "export-video" : "export-audio");
    player.src = source;
    player.hidden = false;
    $("export-ready").textContent = "Ready to preview and download. This file includes the edits you prepared.";
    $("export-ready").hidden = false;
  }

  $("timeline-tracks").addEventListener("click", event => {
    const row = event.target.closest("[data-track]");
    if (!row) return;
    const track = allTracks().find(item => item.id === row.dataset.track);
    const mix = event.target.closest("[data-mix]");
    if (mix) {
      const field = mix.dataset.mix;
      track[field] = !track[field];
      levels();
      drawTimeline();
    } else if (event.target.closest("[data-select], [data-clip]") && !event.target.closest("[data-edge]")) {
      selectTrack(track.id);
    }
  });
  $("timeline-tracks").addEventListener("input", event => {
    if (!event.target.matches("[data-volume]")) return;
    const id = event.target.closest("[data-track]").dataset.track;
    const track = allTracks().find(item => item.id === id);
    track.volume = Number(event.target.value);
    event.target.parentNode.querySelector("output").value = track.volume + "%";
    levels();
  });
  $("timeline-tracks").addEventListener("pointerdown", event => {
    const handle = event.target.closest("[data-edge]");
    if (!handle) return;
    event.preventDefault();
    handle.setPointerCapture(event.pointerId);
    stop();
    const node = handle.closest("[data-clip]");
    const lane = node.parentNode.getBoundingClientRect();
    const edge = handle.dataset.edge;
    const initial = selection().clip[edge];
    const origin = event.clientX;
    const length = total();
    const move = mouse => {
      setTrim(edge, initial + length * (mouse.clientX - origin) / lane.width);
      node.style.cssText = clipStyle(selection().clip, length);
      drawInspector();
    };
    const finish = () => {
      handle.removeEventListener("pointermove", move);
      handle.removeEventListener("lostpointercapture", finish);
      draw();
    };
    handle.addEventListener("pointermove", move);
    handle.addEventListener("lostpointercapture", finish);
  });
  $("timeline-tracks").addEventListener("keydown", event => {
    const handle = event.target.closest("[data-edge]");
    if (!handle || !["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    const edge = handle.dataset.edge;
    stop();
    setTrim(edge, selection().clip[edge] + (event.key === "ArrowLeft" ? -.1 : .1));
    draw();
    $("timeline-tracks").querySelector(`[data-edge="${edge}"]`)?.focus();
  });

  $("play-mix").onclick = () => playing ? stop() : void play(false);
  $("preview-clip").onclick = () => void play(true);
  $("rewind").onclick = () => seek(0);
  $("stop-audio").onclick = () => stop(true);
  $("seek").oninput = event => seek(Number(event.target.value));
  $("ruler").onclick = event => {
    const range = $("ruler").getBoundingClientRect();
    seek((event.clientX - range.left) / range.width * total());
  };
  for (const id of ["clip", "takes"]) $(`tab-${id}`).onclick = () => { inspector = id; drawInspector(); };
  for (const [id, edge] of [["trim-in", "start"], ["trim-out", "end"]]) {
    $(id).onchange = event => {
      stop();
      if (event.target.value !== "") setTrim(edge, Number(event.target.value));
      draw();
    };
  }
  for (const [id, field] of [["fade-in", "fadeIn"], ["fade-out", "fadeOut"]]) {
    $(id).oninput = event => {
      stop();
      selection().clip[field] = Number(event.target.value);
      $(id + "-value").value = selection().clip[field].toFixed(2) + " s";
    };
  }
  $("reset-clip").onclick = () => {
    stop();
    selection().clip = defaultClip(sources.get(selection().clip.source));
    draw();
  };
  $("track-name").onchange = () => {
    const track = selection();
    track.name = $("track-name").value.trim() || track.name;
    draw();
  };
  $("remove-track").onclick = () => {
    const track = selection();
    if (!track) return;
    stop();
    tracks = tracks.filter(item => item !== track);
    selected = tracks[0]?.id;
    draw();
    notice("Track removed. Its saved takes are available in the library.");
  };
  $("save-take").onclick = () => {
    const track = selection();
    const active = takes.get(track.take);
    showName("Keep alternative take", track.name + " edit", active.bin, (name, bin) => {
      storeTake(track, track.clip, name, bin);
      notice("Alternative take kept for this visit. Create a version to save the completed audio.");
    }, "Keep alternative take");
  };
  $("move-bin").onchange = event => {
    const take = takes.get(selection().take);
    take.bin = event.target.value;
    drawLibrary();
    void persistItemLabels(take).catch(error => notice(error.message));
  };
  $("take-history").onclick = event => {
    const item = event.target.closest("[data-take]");
    if (item) useTake(takes.get(item.dataset.take));
  };
  $("save-mix").onclick = () => showName("Create mix version", "", takes.get(selection()?.take)?.bin || "unsorted", saveMix, "Create version");
  $("new-bin").onclick = () => binDialog();
  $("bins").onclick = event => {
    const rename = event.target.closest("[data-bin-rename]");
    const button = event.target.closest("[data-bin]");
    if (rename) binDialog(rename.dataset.binRename);
    else if (button) { filter = button.dataset.bin; drawLibrary(); }
  };
  $("bins").ondblclick = event => {
    const button = event.target.closest("[data-bin]");
    if (button && button.dataset.bin !== "all") binDialog(button.dataset.bin);
  };
  $("asset-list").onclick = event => {
    const button = event.target.closest("button");
    if (!button) return;
    const {use, rename, compare, cloud, remove} = button.dataset;
    try {
      if (use) {
        if (mixes.has(use)) useMix(mixes.get(use));
        else useTake(takes.get(use));
      } else if (rename) {
        const item = takes.get(rename) || mixes.get(rename);
        showName("Rename version", item.name, item.bin, (name, bin) => {
          item.name = name;
          item.bin = bin;
          return persistItemLabels(item);
        });
      } else if (remove) showRemoval(remove);
      else if (compare || cloud) void handoff(mixes.get(compare || cloud), compare ? "compare" : "save", button);
    } catch (error) { notice(error.message); }
  };
  $("asset-list").onchange = event => {
    const id = event.target.dataset.file;
    if (!id) return;
    const item = takes.get(id) || mixes.get(id);
    item.bin = event.target.value;
    draw();
    void persistItemLabels(item).catch(error => notice(error.message));
  };
  $("remove-form").onsubmit = event => {
    event.preventDefault();
    removeVersion(pendingRemoval);
    pendingRemoval = undefined;
    $("remove-dialog").close();
  };
  $("name-form").onsubmit = async event => {
    event.preventDefault();
    const name = $("edit-name").value.trim();
    const button = event.submitter;
    if (!name) { $("name-error").textContent = "Enter a name."; return; }
    button.disabled = true;
    try {
      await nameAction(name, $("name-bin").value);
      $("name-dialog").close();
      draw();
    } catch (error) { $("name-error").textContent = error.message; }
    finally { button.disabled = false; }
  };

  $("add-track").onclick = () => addDialog(null);
  $("add-take").onclick = () => addDialog(selection());
  $("add-source").onchange = updateAdd;
  for (const id of categoryIds) {
    $(id).onchange = () => { categoryWasChosen = true; };
  }
  $("add-form").onsubmit = async event => {
    event.preventDefault();
    const button = event.submitter;
    button.disabled = true;
    try {
      const option = $("add-source").value;
      const file = option === "upload" ? $("audio-file").files[0] : null;
      if (option === "upload" && (!file?.size || file.size > 25 * 1024 * 1024)) {
        throw new Error("Choose an audio file up to 25 MB.");
      }
      const record = file ? {id: uid(), name: file.name.replace(/\.[^.]+$/, "")} : media.get(option);
      const source = await sourceFor(record, file);
      const name = $("add-name").value.trim() || record.name.slice(0, 80);
      const kind = targetTrack?.kind || categoryIds.map(id => $(id)).find(input => input.checked)?.value;
      if (!["Ambience", "Action & Foley", "Music"].includes(kind)) {
        throw new Error("Choose a category for this audio layer.");
      }
      stop();
      addAudio(source, name, kind, targetTrack);
      $("add-dialog").close();
      draw();
      notice("Audio added to the workspace.");
    } catch (error) { $("add-error").textContent = error.message; }
    finally { button.disabled = false; }
  };

  $("format").onchange = $("scope").onchange = updateExport;
  $("export-name").oninput = updateDownloadName;
  $("export-name").onkeydown = event => {
    if (event.key === "Enter") { event.preventDefault(); updateDownloadName(); }
  };
  $("export-mix").onclick = () => {stop(); updateExport(); openDialog($("export-dialog"));};
  $("export-form").onsubmit = async event => {
    event.preventDefault();
    const format = $("format").value;
    const single = $("scope").value === "clip" && format !== "mp4";
    const track = selection();
    $("start-export").disabled = $("format").disabled = $("scope").disabled = true;
    $("start-export").textContent = "Preparing…";
    $("export-link").hidden = true;
    $("export-error").textContent = "";
    clearExportPlayback(true);
    try {
      stop();
      const duration = single ? track.clip.end - track.clip.start : total();
      const blob = await A.render(rowsFor(single ? [track] : allTracks()), duration, single);
      if (format === "wav") {
        if (exportUrl) URL.revokeObjectURL(exportUrl);
        exportUrl = URL.createObjectURL(blob);
        download(exportUrl, single ? "scenesound_clip.wav" : "scenesound_mix.wav");
      } else {
        const result = await request("export", {format, wav: await blobBase64(blob), picture: picture?.id, single});
        download(result.url, result.filename);
      }
    } catch (error) { $("export-error").textContent = error.message; }
    finally {
      $("start-export").textContent = "Prepare download";
      $("start-export").disabled = $("format").disabled = false;
      $("scope").disabled = format === "mp4" || !selection();
    }
  };

  for (const button of document.querySelectorAll("[data-close]")) {
    button.onclick = () => button.closest("dialog").close();
  }

  $("export-dialog").addEventListener("close", () => clearExportPlayback());
  for (const id of ["export-audio", "export-video"]) {
    $(id).addEventListener("play", () => {
      stop();
      $(id === "export-audio" ? "export-video" : "export-audio").pause();
      window.parent.postMessage("scenesound:comparison-play", "*");
    });
  }
  window.addEventListener("message", event => {
    if (event.source === window.parent && event.data === "scenesound:pause") {
      stop();
      clearExportPlayback();
    }
  });

  let pendingUpdate = Promise.resolve();
  window.addEventListener("message", event => {
    if (event.source !== window.parent || event.data?.type !== "streamlit:render") return;
    const {workspace, response} = event.data.args;
    const request = requests.get(response?.id);
    if (request) {
      clearTimeout(request.timeout);
      requests.delete(response.id);
      if (response.error) request.reject(new Error(response.error));
      else request.resolve(response);
    }
    pendingUpdate = pendingUpdate.then(() => update(workspace)).catch(error => notice(error.message));
  });
  post("componentReady", {apiVersion: 1});
  new ResizeObserver(resize).observe(document.querySelector(".workspace"));
  resize();
})();
