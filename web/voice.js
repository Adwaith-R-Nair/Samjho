// Browser voice channel. Mic -> 16 kHz PCM16 binary frames over /ws/browser; the server sends back PCM16
// 16 kHz audio (played gaplessly) and JSON UI events (passed to window.samjhoHandleEvent).
// Half duplex: while Samjho's voice is playing, and for a short tail after, the mic sends silence, so laptop
// speakers do not feed her own voice back as the borrower's answer.
// Visuals: two AnalyserNodes in this same AudioContext. Each played buffer also feeds Samjho's analyser (a
// second connection from the same source, so the gapless queue and its timing are untouched); the mic source
// also feeds hers through a gate that is shut whenever the mic is sending silence. Both analysers end in a
// zero-gain sink, so nothing extra is audible. They drive the print (window.samjhoField) and the voice notes.
(() => {
  const RATE = 16000;
  const TAIL = 0.3; // seconds of mic silence after playback ends (room echo, output latency)
  const CUSHION = 0.12; // playback lead after a gap, absorbs network jitter
  const AUDIO_WAIT_MS = 25000; // wait for a greeting or reply, never time the person's silence

  let ws = null;
  let ctx = null;
  let stream = null;
  let capture = null;
  let micTimer = null;
  let reconnecting = false;
  let micIssue = "";
  let muted = false;
  let playHead = 0;
  let sources = [];
  let finished = false;
  let audioDeadline = null;
  let statusEl = null;
  let lastStatus = "";
  let an = null; // { samjho, her } AnalyserNodes
  let herGate = null; // GainNode: mic -> her analyser, open only while the mic is open

  function analysers(c) {
    const sink = c.createGain();
    sink.gain.value = 0;
    sink.connect(c.destination);
    const make = () => {
      const a = c.createAnalyser();
      a.fftSize = 1024;
      a.smoothingTimeConstant = 0.5;
      a.minDecibels = -96;
      a.maxDecibels = -22;
      a.connect(sink);
      return a;
    };
    return { samjho: make(), her: make() };
  }

  // The session view's status row: who is speaking and the mic state (#status), the recording note
  // (#recNote) and the End button (#voiceEnd).
  function ui() {
    if (statusEl) return statusEl;
    statusEl = {
      text: document.getElementById("status"),
      rec: document.getElementById("recNote"),
      end: document.getElementById("voiceEnd"),
      resume: document.getElementById("resumeMic"),
    };
    statusEl.resume?.addEventListener("click", resumeMic);
    statusEl.end.addEventListener("click", () => {
      if (ws || ctx) stop("Session ended.");
    });
    return statusEl;
  }

  function status(text, live = true) {
    if (text === lastStatus) return;
    lastStatus = text;
    const el = ui();
    el.text.textContent = window.sipUI?.t(text) ?? text;
    el.end.hidden = !live;
  }

  function botAudible() {
    return ctx !== null && ctx.currentTime < playHead + TAIL;
  }

  const connected = () => ws?.readyState === WebSocket.OPEN && !finished;
  const paused = () => ctx?.state === "suspended" || ctx?.state === "interrupted";
  const waiting = () => audioDeadline !== null || botAudible();
  const micOpen = () => connected() && !waiting() && !paused() && !muted && !reconnecting &&
    Boolean(capture?.ready);

  function refresh() {
    const button = ui().resume;
    const live = connected();
    if (button) {
      const disabled = !live || reconnecting || (waiting() && !paused());
      if (button.hidden !== !live) button.hidden = !live;
      if (button.disabled !== disabled) button.disabled = disabled;
    }
    if (!live) return;
    const retry = button ? "Choose Resume mic." : "Check your microphone or start again.";
    if (paused()) status("Browser audio paused. " + retry);
    else if (audioDeadline !== null) status("Waiting for Samjho. Your mic is paused.");
    else if (botAudible()) status("Samjho is speaking. Your mic is paused.");
    else if (reconnecting) status("Reconnecting your microphone...");
    else if (muted) status("Microphone muted. Unmute it on your device.");
    else if (micIssue) status(micIssue + " " + retry);
    else status(capture?.ready ? "Listening. Speak now." : "Checking your microphone...");
  }

  // A suspended clock also freezes queued playback. Restart the clock even if the
  // speaker is still busy, but never attach a new input during that prompt.
  function wakeAudio() {
    if (!ctx || finished || !paused() || document.hidden) return;
    const opening = ctx;
    opening.resume().catch(() => {
      if (ctx === opening) refresh();
    });
  }
  document.addEventListener?.("visibilitychange", wakeAudio);
  window.addEventListener?.("focus", wakeAudio);

  function acquireMic() {
    return navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
  }

  function disconnectInput() {
    if (!capture) return;
    capture.node.port.onmessage = null;
    capture.node.disconnect?.();
    capture.source.disconnect?.();
    capture.sink.disconnect?.();
    capture = null;
  }

  function attachInput(input) {
    const next = {
      source: ctx.createMediaStreamSource(input),
      node: new AudioWorkletNode(ctx, "samjho-mic"),
      sink: ctx.createGain(), ready: false, frames: false,
    };
    next.sink.gain.value = 0;
    next.node.port.onmessage = event => {
      if (capture !== next) return;
      next.frames = next.ready = true;
      micIssue = "";
      onMic(event);
    };
    next.source.connect(next.node);
    next.node.connect(next.sink).connect(ctx.destination);
    next.source.connect(herGate);
    disconnectInput();
    capture = next;
  }

  function useStream(input) {
    const previous = stream;
    if (input.getTracks().some(t => t.readyState === "ended")) throw new Error("Microphone disconnected.");
    attachInput(input);
    stream = input;
    micIssue = "";
    muted = input.getTracks().some(t => t.muted);
    for (const track of input.getTracks()) {
      track.addEventListener("ended", () => {
        if (stream === input && !finished) stop("Microphone disconnected. Start again or type instead.");
      }, {once: true});
      for (const name of ["mute", "unmute"]) {
        track.addEventListener(name, () => {
          if (stream !== input || finished) return;
          muted = name === "mute";
          capture.ready = false;
          refresh();
          if (!muted) wakeAudio();
        });
      }
    }
    if (previous !== input) previous?.getTracks().forEach(t => t.stop());
  }

  async function resumeMic() {
    if (!connected() || reconnecting) return;
    if (paused()) { wakeAudio(); return; }
    if (waiting()) return;
    const socket = ws;
    reconnecting = true;
    refresh();
    let input;
    try {
      input = await acquireMic();
      if (ws !== socket || !connected() || waiting() || paused()) return;
      useStream(input);
      input = null;
    } catch {
      if (ws === socket) micIssue = "Could not reconnect the microphone.";
    } finally {
      input?.getTracks().forEach(t => t.stop());
      if (ws === socket) {
        reconnecting = false;
        refresh();
      }
    }
  }

  // The worklet posts every 20 ms, even in a quiet room. Missing frames are a
  // capture failure. Rebuild the graph once per outage without requesting access.
  function watchMic(socket) {
    micTimer = setTimeout(() => {
      if (ws !== socket || finished) return;
      if (connected() && !capture.frames && !waiting() && !paused() &&
          !muted && !reconnecting && !document.hidden) {
        capture.ready = false;
        if (!micIssue) {
          try { attachInput(stream); } catch { /* Manual retry remains available. */ }
          micIssue = "Microphone audio stopped.";
        }
      }
      capture.frames = false;
      refresh();
      watchMic(socket);
    }, 1500);
  }

  function expectAudio() {
    const socket = ws;
    clearTimeout(audioDeadline);
    audioDeadline = setTimeout(() => {
      if (ws === socket) stop("No voice reply arrived. Start again or type instead.");
    }, AUDIO_WAIT_MS);
    refresh();
  }

  function play(buffer) {
    const pcm = new Int16Array(buffer);
    if (!pcm.length || !ctx) return;
    clearTimeout(audioDeadline);
    audioDeadline = null;
    const samples = new Float32Array(pcm.length);
    for (let i = 0; i < pcm.length; i++) samples[i] = pcm[i] / 32768;
    const audio = ctx.createBuffer(1, samples.length, RATE);
    audio.copyToChannel(samples, 0);
    const src = ctx.createBufferSource();
    src.buffer = audio;
    src.connect(ctx.destination);
    if (an) src.connect(an.samjho);
    const now = ctx.currentTime;
    if (playHead < now) playHead = now + CUSHION;
    src.start(playHead);
    window.samjhoNotes?.audio(playHead, playHead + audio.duration);
    playHead += audio.duration;
    refresh();
    sources.push(src);
    src.onended = () => {
      sources = sources.filter((s) => s !== src);
    };
  }

  function clearPlayback() {
    sources.forEach((s) => {
      try {
        s.stop();
      } catch (e) {
        /* already stopped */
      }
    });
    sources = [];
    playHead = 0;
  }

  function onMessage(msg) {
    if (typeof msg.data !== "string") {
      play(msg.data);
      return;
    }
    const ev = JSON.parse(msg.data);
    if (ev.type === "clear") {
      clearPlayback();
      refresh();
      return;
    }
    if (ev.type === "say" || ev.type === "heard") expectAudio();
    if (ev.type === "record" || (ev.type === "guide" && ev.intent === "stop") ||
        ((ev.type === "challenge" || ev.type === "invest") && ev.finished)) {
      finished = true;
      refresh();
    }
    if (ev.type === "case" && ["KEY_NOT_SET","BUSY","VOICE_UNAVAILABLE"].includes(ev.case)) {
      // The page unlocks typed controls when the status changes and the mic
      // is inactive. A broken service may never deliver a socket close.
      stop(ev.detail || "Voice unavailable. Type instead.");
    }
    window.samjhoHandleEvent(ev);
  }

  function onMic(e) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    const speaking = !micOpen();
    ws.send(speaking ? new ArrayBuffer(e.data.byteLength) : e.data);
    // Her analyser hears exactly what the server hears: nothing while Samjho is audible.
    if (herGate) herGate.gain.setTargetAtTime(speaking ? 0 : 1, ctx.currentTime, 0.01);
    refresh();
  }

  function recording(on) {
    ui().rec.hidden = !on;
  }

  async function start(lang, loan = "", practice = "") {
    if (ws || ctx) stop();
    // Only with the consent box ticked: the person speaking agrees to be recorded and shown as a demo replay.
    const record = Boolean(document.getElementById("recordConsent")?.checked);
    finished = false;
    lastStatus = "";
    // Created inside the click so the browser lets it play sound.
    ctx = new AudioContext();
    status("Asking for your microphone...");
    const opening = ctx;
    opening.onstatechange = () => {
      if (ctx !== opening || finished) return;
      refresh();
      wakeAudio();
    };
    wakeAudio();
    try {
      await connect(opening, lang, loan, practice, record);
    } catch (error) {
      if (ctx !== opening) return; // a late denial from a cancelled permission prompt
      stop("Microphone unavailable. Type instead.");
      throw error;
    }
  }

  async function connect(opening, lang, loan, practice, record) {
    const acquired = await acquireMic();
    if (ctx !== opening) {
      acquired.getTracks().forEach(t=>t.stop());
      return;
    }
    stream = acquired; // Cancellation must release the track even while the worklet is loading.
    await opening.audioWorklet.addModule("/static/mic-worklet.js");
    if (ctx !== opening) return;
    an = analysers(ctx);
    herGate = ctx.createGain();
    herGate.gain.value = 0;
    herGate.connect(an.her);
    useStream(acquired);
    window.samjhoField?.attach(an);

    const proto = location.protocol === "https:" ? "wss" : "ws";
    const params = new URLSearchParams({lang,record:record ? "1" : "0"});
    if (loan) params.set("loan",loan);
    if (["guide","lab","invest"].includes(practice)) params.set(practice,"1");
    ws = new WebSocket(`${proto}://${location.host}/ws/browser?${params}`);
    const socket = ws;
    recording(record);
    ws.binaryType = "arraybuffer";
    status("Connecting...");
    expectAudio();
    ws.onmessage = event => { if (ws === socket) onMessage(event); };
    ws.onopen = () => { if (ws === socket) refresh(); };
    watchMic(socket);
    ws.onclose = () => {
      if (ws !== socket) return;
      const done = finished;
      if (!done) clearPlayback();
      release();
      status(done ? "Session complete." : "Disconnected. Start again or type instead.", false);
    };
    ws.onerror = () => {
      if (ws === socket) stop("Could not reach the voice server. Start again or type instead.");
    };
  }

  function release() {
    clearTimeout(audioDeadline);
    clearTimeout(micTimer);
    audioDeadline = null;
    recording(false);
    const old = stream;
    stream = null;
    disconnectInput();
    old?.getTracks().forEach(t => t.stop());
    reconnecting = false;
    micIssue = "";
    muted = false;
    // Let queued audio (the goodbye) finish before closing the audio context.
    const c = ctx;
    const wait = c ? Math.max(0, (playHead - c.currentTime) * 1000) + 300 : 0;
    if (c) setTimeout(() => c.close().catch(() => {}), wait);
    ws = null;
    ctx = null;
    refresh();
    sources = [];
    playHead = 0;
    // The print keeps reading Samjho's analyser while the goodbye plays out, then falls back to idle.
    const a = an;
    setTimeout(() => {
      if (an === a) {
        if (a && window.samjhoField?.analysers.samjho === a.samjho) window.samjhoField.attach(null);
        an = null;
      }
    }, wait);
    herGate = null;
  }

  function stop(message) {
    const socket = ws;
    finished = true;
    if (socket) {
      socket.onclose = null;
      socket.close();
    }
    clearPlayback();
    release();
    if (message) status(message, false);
  }

  window.samjhoVoice = {
    start,
    stop,
    active: () => ws !== null || ctx !== null,
    // For the voice notes: the analysers, the audio clock, and whether her mic is open (not gated).
    analysers: () => an,
    now: () => (ctx ? ctx.currentTime : null),
    micOpen,
  };
})();
