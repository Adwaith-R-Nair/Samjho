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
  let micNode = null;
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
    };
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

  function expectAudio() {
    const socket = ws;
    clearTimeout(audioDeadline);
    audioDeadline = setTimeout(() => {
      if (ws === socket) stop("No voice reply arrived. Start again or type instead.");
    }, AUDIO_WAIT_MS);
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
      return;
    }
    if (ev.type === "say") expectAudio();
    if (ev.type === "record" || (ev.type === "guide" && ev.intent === "stop") ||
        ((ev.type === "challenge" || ev.type === "invest") && ev.finished)) finished = true;
    if (ev.type === "case" && ["KEY_NOT_SET","BUSY","VOICE_UNAVAILABLE"].includes(ev.case)) {
      // The page unlocks typed controls when the status changes and the mic
      // is inactive. A broken service may never deliver a socket close.
      stop(ev.detail || "Voice unavailable. Type instead.");
    }
    window.samjhoHandleEvent(ev);
  }

  function onMic(e) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    const speaking = finished || audioDeadline !== null || botAudible();
    ws.send(speaking ? new ArrayBuffer(e.data.byteLength) : e.data);
    // Her analyser hears exactly what the server hears: nothing while Samjho is audible.
    if (herGate) herGate.gain.setTargetAtTime(speaking ? 0 : 1, ctx.currentTime, 0.01);
    if (!finished && audioDeadline === null) {
      status(speaking ? "Samjho is speaking. Your mic is paused." : "Listening. Speak now.");
    }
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
    try {
      await connect(opening, lang, loan, practice, record);
    } catch (error) {
      if (ctx !== opening) return; // a late denial from a cancelled permission prompt
      stop("Microphone unavailable. Type instead.");
      throw error;
    }
  }

  async function connect(opening, lang, loan, practice, record) {
    const acquired = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true },
    });
    if (ctx !== opening) {
      acquired.getTracks().forEach(t=>t.stop());
      return;
    }
    stream = acquired;
    for (const track of stream.getTracks()) {
      track.addEventListener("ended", () => {
        if (ctx === opening && !finished) stop("Microphone disconnected. Start again or type instead.");
      }, {once: true});
    }
    await ctx.audioWorklet.addModule("/static/mic-worklet.js");
    if (ctx !== opening) return;
    const source = ctx.createMediaStreamSource(stream);
    micNode = new AudioWorkletNode(ctx, "samjho-mic");
    micNode.port.onmessage = event => { if (ctx === opening) onMic(event); };
    source.connect(micNode);
    // Keep the worklet pulled by the graph without making the mic audible.
    const mute = ctx.createGain();
    mute.gain.value = 0;
    micNode.connect(mute).connect(ctx.destination);
    // The visuals' tap: the same source, before the worklet, into her analyser through the half-duplex gate.
    an = analysers(ctx);
    herGate = ctx.createGain();
    herGate.gain.value = 0;
    source.connect(herGate).connect(an.her);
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
    audioDeadline = null;
    recording(false);
    if (stream) stream.getTracks().forEach((t) => t.stop());
    if (micNode) micNode.port.onmessage = null;
    // Let queued audio (the goodbye) finish before closing the audio context.
    const c = ctx;
    const wait = c ? Math.max(0, (playHead - c.currentTime) * 1000) + 300 : 0;
    if (c) setTimeout(() => c.close().catch(() => {}), wait);
    ws = null;
    stream = null;
    micNode = null;
    ctx = null;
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
    micOpen: () => Boolean(ws && ws.readyState === WebSocket.OPEN && audioDeadline === null && !botAudible() && !finished),
  };
})();
