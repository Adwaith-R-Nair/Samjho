// Replay of a recorded, consented session: plays its audio and feeds its UI events to window.samjhoHandleEvent
// at the times they happened, so the transcript, fact chips and record appear in sync. Seeking re-renders.
// The recording plays through an AudioContext (made inside the click that opens it) into two AnalyserNodes,
// so the print and the voice notes move with it as in a live session. The file is one mono mix of both voices:
// the voice notes say whose turn it is (speaker()), which opens that voice's analyser. Its loudness envelope
// is also decoded once, so every voice note's waveform is the real recording, even after a seek.
(() => {
  let box = null;
  let list = [];
  let events = [];
  let next = 0;
  let timer = null;
  let audio = null;
  let wallStart = 0;
  let ctx = null;
  let an = null;
  let gates = null;
  let env = null; // { rate, data: Float32Array } loudness at 50 Hz, 0..1
  let loadId = 0;

  // Once per page, inside a user gesture: the <audio> element now plays through this graph.
  function graph() {
    if (ctx || !audio) return;
    const AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return;
    ctx = new AC();
    const src = ctx.createMediaElementSource(audio);
    src.connect(ctx.destination);
    const sink = ctx.createGain();
    sink.gain.value = 0;
    sink.connect(ctx.destination);
    an = {};
    gates = {};
    for (const who of ["samjho", "her"]) {
      const a = ctx.createAnalyser();
      a.fftSize = 1024;
      a.smoothingTimeConstant = 0.5;
      a.minDecibels = -96;
      a.maxDecibels = -22;
      a.connect(sink);
      const g = ctx.createGain();
      g.gain.value = who === "samjho" ? 1 : 0;
      src.connect(g).connect(a);
      an[who] = a;
      gates[who] = g;
    }
  }

  function speaker(who) {
    if (!gates) return;
    gates.samjho.gain.setTargetAtTime(who === "her" ? 0 : 1, ctx.currentTime, 0.03);
    gates.her.gain.setTargetAtTime(who === "her" ? 1 : 0, ctx.currentTime, 0.03);
  }

  // Loudness envelope of the recording (no gesture needed: an OfflineAudioContext only decodes).
  async function loadEnvelope(url, id) {
    try {
      const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
      const res = await fetch(url);
      if (!OAC || !res.ok) return;
      const buf = await new OAC(1, 1, 16000).decodeAudioData(await res.arrayBuffer());
      const d = buf.getChannelData(0);
      const hop = Math.round(buf.sampleRate / 50);
      const n = Math.ceil(d.length / hop);
      const data = new Float32Array(n);
      for (let i = 0; i < n; i++) {
        let s = 0;
        const a = i * hop;
        const b = Math.min(d.length, a + hop);
        for (let k = a; k < b; k++) s += d[k] * d[k];
        data[i] = Math.sqrt(s / Math.max(1, b - a));
      }
      const ref = Array.from(data).sort((x, y) => x - y)[Math.floor(n * 0.95)] || 1;
      for (let i = 0; i < n; i++) data[i] = Math.min(1, (data[i] / ref) * 0.85);
      if (id === loadId) env = { rate: 50, data };
    } catch (e) {
      /* no waveforms; the replay itself still plays */
    }
  }

  // n bars of the recording's loudness between s and e seconds (null until decoded).
  function envelope(s, e, n) {
    if (!env || !(e > s)) return null;
    const out = new Float32Array(n);
    for (let i = 0; i < n; i++) {
      const a = Math.floor((s + ((e - s) * i) / n) * env.rate);
      const b = Math.max(a + 1, Math.floor((s + ((e - s) * (i + 1)) / n) * env.rate));
      let m = 0;
      for (let k = a; k < b && k < env.data.length; k++) m = Math.max(m, env.data[k]);
      out[i] = m;
    }
    return out;
  }

  // ---------------------------------------------------------------- the replay player
  // The REPLAY badge stays visible the whole time. The transport: play or pause, a scrubber whose markers are
  // the voice notes (teal Samjho, rose her), the time, and speed 1x, 1.5x or 2x. The <audio> element has no
  // controls of its own; it only plays.
  const PLAY_SVG = '<svg viewBox="0 0 14 14" aria-hidden="true"><path d="M3 1.8v10.4L12 7z"/></svg>';
  const PAUSE_SVG = '<svg viewBox="0 0 14 14" aria-hidden="true"><rect x="3" y="2" width="3" height="10" rx="1"/><rect x="8" y="2" width="3" height="10" rx="1"/></svg>';
  const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  let hasAudio = false;
  let paused = false; // no-audio replays: the wall clock is paused
  let base = 0; // no-audio replays: replay time at wallStart
  let rate = 1;
  let duration = 0;
  let dragging = false;

  function ui() {
    if (box) return box;
    box = document.createElement("div");
    box.className = "replay-box";
    box.innerHTML = `
      <p class="replay-badge">REPLAY of a real consented session, not live.</p>
      <div class="replay-pick" hidden>
        <label class="muted">Recorded session:
          <select class="replay-select"></select>
        </label>
        <button type="button" class="replay-play">Play</button>
      </div>
      <audio class="replay-audio" preload="auto"></audio>
      <div class="replay-transport" hidden>
        <button type="button" class="rp-play" aria-label="Pause">${PAUSE_SVG}</button>
        <div class="rp-track" role="slider" tabindex="0" aria-label="Replay position" aria-valuemin="0" aria-valuemax="0" aria-valuenow="0" aria-valuetext="0:00">
          <div class="rp-rail"><div class="rp-fill"></div></div>
          <div class="rp-marks"></div>
          <div class="rp-head"></div>
        </div>
        <span class="rp-time tnum">0:00 / 0:00</span>
        <span class="rp-speed" role="group" aria-label="Replay speed">
          <button type="button" data-rate="1" aria-pressed="true">1x</button><button type="button" data-rate="1.5" aria-pressed="false">1.5x</button><button type="button" data-rate="2" aria-pressed="false">2x</button>
        </span>
      </div>`;
    box.querySelector(".replay-play").onclick = () => {
      graph();
      const m = list[box.querySelector(".replay-select").selectedIndex];
      if (m) play(m).catch((e) => badge(e.message));
    };
    audio = box.querySelector(".replay-audio");
    audio.addEventListener("seeked", () => {
      if (events.length) rerender(audio.currentTime);
    });
    audio.addEventListener("loadedmetadata", () => {
      if (isFinite(audio.duration)) duration = audio.duration;
      marks();
    });
    ["play", "pause", "ended"].forEach((t) => audio.addEventListener(t, transport));
    box.querySelector(".rp-play").onclick = toggle;
    box.querySelectorAll(".rp-speed button").forEach((b) => (b.onclick = () => setRate(parseFloat(b.dataset.rate))));
    const track = box.querySelector(".rp-track");
    const at = (e) => {
      const r = track.getBoundingClientRect();
      return Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * duration;
    };
    track.addEventListener("pointerdown", (e) => {
      if (e.target.closest(".rp-mark") || !duration) return;
      dragging = true;
      track.setPointerCapture(e.pointerId);
      head(at(e));
    });
    track.addEventListener("pointermove", (e) => dragging && head(at(e)));
    track.addEventListener("pointerup", (e) => {
      if (!dragging) return;
      dragging = false;
      seek(at(e));
    });
    track.addEventListener("keydown", (e) => {
      const t = now();
      const to = { ArrowRight: t + 5, ArrowLeft: t - 5, Home: 0, End: duration - 0.5 }[e.key];
      if (to === undefined) return;
      e.preventDefault();
      seek(Math.max(0, Math.min(duration, to)));
    });
    // Shown in the session view, above the conversation.
    const host = document.getElementById("sessionStatus");
    if (host) host.appendChild(box);
    else {
      const tiles = document.getElementById("tiles");
      tiles.parentNode.insertBefore(box, tiles.nextSibling);
    }
    return box;
  }

  function badge(text) {
    ui().querySelector(".replay-badge").textContent = text;
  }

  function label(m) {
    const date = (m.started_at || "").slice(0, 10);
    const lang = m.lang === "en" ? "English" : "Hindi";
    const score = m.right_first_answer == null ? "" : `, within tolerance ${m.right_first_answer}/5 first, ${m.right_after_samjho}/5 after`;
    return `${date}, ${m.channel === "phone" ? "phone call" : "browser"}, ${lang}, ${Math.round(m.duration_s || 0)} s${score}`;
  }

  function now() {
    if (hasAudio) return audio.currentTime;
    return paused ? base : base + ((performance.now() - wallStart) / 1000) * rate;
  }

  function isPlaying() {
    return Boolean(events.length && (hasAudio ? !audio.paused : !paused));
  }

  // The voice notes as markers on the scrubber: Samjho's lines (a reply's lines are one marker) and her answers.
  function marks() {
    const host = box && box.querySelector(".rp-marks");
    if (!host) return;
    host.innerHTML = "";
    if (!duration || !events.length) return;
    let lastSay = -9;
    for (const e of events) {
      let at = null;
      let who = "";
      if (e.type === "say" && e.t - lastSay > 1.0) {
        at = e.t;
        who = "s";
        lastSay = e.t;
      } else if (e.type === "heard") {
        const words = String(e.text || "").trim().split(/\s+/).filter(Boolean).length;
        at = Math.max(0, e.t - (0.8 + words * 0.42));
        who = "h";
      }
      if (at === null) continue;
      const b = document.createElement("button");
      b.type = "button";
      b.className = `rp-mark ${who}`;
      b.tabIndex = -1;
      b.style.left = `${Math.min(100, (at / duration) * 100)}%`;
      b.setAttribute("aria-label", `${who === "s" ? "Samjho" : "Her answer"} at ${clock(at)}`);
      b.title = `${who === "s" ? "Samjho" : "Her"}, ${clock(at)}`;
      b.onclick = () => seek(at);
      host.appendChild(b);
    }
  }

  function head(t) {
    if (!box || !duration) return;
    const f = Math.max(0, Math.min(1, t / duration));
    box.querySelector(".rp-fill").style.width = `${f * 100}%`;
    box.querySelector(".rp-head").style.left = `${f * 100}%`;
    const track = box.querySelector(".rp-track");
    track.setAttribute("aria-valuemax", String(Math.round(duration)));
    track.setAttribute("aria-valuenow", String(Math.round(t)));
    track.setAttribute("aria-valuetext", clock(t));
    box.querySelector(".rp-time").textContent = `${clock(t)} / ${clock(duration)}`;
  }

  function transport() {
    if (!box) return;
    const p = isPlaying();
    const btn = box.querySelector(".rp-play");
    btn.innerHTML = p ? PAUSE_SVG : PLAY_SVG;
    btn.setAttribute("aria-label", p ? "Pause" : "Play");
    if (!dragging) head(now());
  }

  function toggle() {
    if (!events.length) return;
    if (hasAudio) {
      if (ctx) ctx.resume().catch(() => {});
      if (audio.paused) audio.play().catch(() => {});
      else audio.pause();
    } else {
      base = now();
      wallStart = performance.now();
      paused = !paused;
    }
    transport();
  }

  function setRate(r) {
    if (!hasAudio) {
      base = now();
      wallStart = performance.now();
    }
    rate = r;
    if (audio) audio.playbackRate = r;
    box.querySelectorAll(".rp-speed button").forEach((b) => b.setAttribute("aria-pressed", String(parseFloat(b.dataset.rate) === r)));
  }

  function dispatchUntil(t) {
    while (next < events.length && events[next].t <= t) {
      const { t: at, ...ev } = events[next++];
      window.samjhoHandleEvent(ev, at);
    }
  }

  function rerender(t) {
    window.samjhoReset();
    next = 0;
    dispatchUntil(t);
    transport();
  }

  function stop() {
    if (timer) clearInterval(timer);
    timer = null;
    if (audio) {
      audio.pause();
      audio.removeAttribute("src");
      audio.load();
    }
    hasAudio = false;
    events = [];
    next = 0;
    env = null;
    loadId++;
    if (box) {
      box.querySelector(".replay-transport").hidden = true;
      box.querySelector(".rp-marks").innerHTML = "";
    }
    if (an && window.samjhoField?.analysers.samjho === an.samjho) window.samjhoField.attach(null);
    // The page keeps one replay AudioContext; it sleeps while nothing is replaying.
    if (ctx && ctx.state === "running") ctx.suspend().catch(() => {});
  }

  // Seek to t seconds (a voice note or a marker was tapped). With audio, its seeked event re-renders the panel.
  function seek(t) {
    if (!events.length) return;
    t = Math.max(0, t);
    if (hasAudio) {
      if (ctx) ctx.resume().catch(() => {});
      audio.currentTime = t;
      if (audio.paused) audio.play().catch(() => {});
    } else {
      base = t;
      wallStart = performance.now();
      paused = false;
      rerender(t);
    }
    head(t);
  }

  async function play(m) {
    stop();
    window.samjhoReset();
    const res = await fetch(`/api/replays/${encodeURIComponent(m.id)}/events`);
    if (!res.ok) throw new Error("This replay could not be loaded.");
    events = await res.json();
    const date = (m.started_at || "").slice(0, 10);
    badge(`REPLAY of a real consented session, not live. Recorded ${date}.`);
    duration = m.duration_s || (events.length ? events[events.length - 1].t + 2 : 0);
    hasAudio = Boolean(m.has_audio);
    box.querySelector(".replay-transport").hidden = false;
    setRate(rate);
    marks();
    if (hasAudio) {
      audio.src = `/api/replays/${encodeURIComponent(m.id)}/audio`;
      audio.playbackRate = rate;
      if (ctx) {
        ctx.resume().catch(() => {});
        window.samjhoField?.attach(an);
      }
      loadEnvelope(audio.src, ++loadId);
      // Browsers may block autoplay; then the person presses play and the panel follows.
      audio.play().catch(() => transport());
    } else {
      base = 0;
      paused = false;
      wallStart = performance.now();
    }
    timer = setInterval(() => {
      dispatchUntil(now());
      transport();
    }, 50);
  }

  async function open() {
    ui();
    graph(); // inside the tile's click, so the recording may play
    badge("REPLAY of a real consented session, not live.");
    const res = await fetch("/api/replays");
    list = res.ok ? await res.json() : [];
    if (!list.length) {
      badge("REPLAY: no recorded session yet.");
      return;
    }
    const pick = box.querySelector(".replay-pick");
    const select = box.querySelector(".replay-select");
    select.innerHTML = "";
    list.forEach((m) => {
      const opt = document.createElement("option");
      opt.textContent = label(m);
      select.appendChild(opt);
    });
    pick.hidden = list.length < 2;
    if (list.length === 1) await play(list[0]);
  }

  // Starting any other session stops the replay first, so its events never mix into a live panel.
  document.getElementById("tiles").addEventListener(
    "click",
    (e) => {
      const tile = e.target.closest(".tile");
      if (tile && tile.dataset.mode !== "replay") stop();
    },
    true,
  );

  window.samjhoReplay = {
    open,
    stop,
    seek,
    speaker,
    envelope,
    // The replay clock in seconds while one is loaded, else null.
    time: () => (events.length ? now() : null),
    // When she was speaking: before each of her recognised answers, by its length (the mix has no labels).
    herWindows: () =>
      events
        .filter((e) => e.type === "heard")
        .map((e) => {
          const words = String(e.text || "").trim().split(/\s+/).filter(Boolean).length;
          return [Math.max(0, e.t - (0.8 + words * 0.42)), e.t - 0.2];
        }),
    playing: isPlaying,
    rate: () => rate,
  };
})();
