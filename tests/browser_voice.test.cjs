// Run with node --test tests/browser_voice.test.cjs. No device, browser or network needed.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const { runInNewContext } = require("node:vm");
const code = readFileSync(join(__dirname, "..", "web", "voice.js"), "utf8");

function setup() {
  const sockets = [], tracks = [], ports = [], events = [], timers = new Set();
  const view = { status: {}, voiceEnd: { addEventListener() {} }, recNote: {} };
  const node = () => ({ connect: n => n, gain: {setTargetAtTime() {}}, start() {}, stop() {} });
  class Socket {
    static OPEN = 1;
    readyState = 1;
    sent = [];
    constructor() { sockets.push(this); }
    close() { this.closed = true; }
    send(frame) { this.sent.push(new Int16Array(frame)[0]); }
  }
  class Context {
    currentTime = 1;
    audioWorklet = { async addModule() {} };
    createGain = node;
    createAnalyser = node;
    createMediaStreamSource = node;
    createBufferSource = node;
    createBuffer() { return { duration: 0.1, copyToChannel() {} }; }
    async close() {}
  }
  const devices = { async getUserMedia() {
    const track = { stop() { this.stopped = true; }, addEventListener(name, fn) { this[name] = fn; } };
    tracks.push(track);
    return { getTracks: () => [track] };
  }};
  const window = { samjhoHandleEvent: ev => events.push(ev) };
  runInNewContext(code, {
    window, document: {getElementById: id => view[id]}, navigator: {mediaDevices: devices},
    AudioContext: Context, AudioWorkletNode: class { constructor() {
      this.port = {};
      ports.push(this.port);
      this.connect = n => n;
    }},
    WebSocket: Socket, location: { protocol: "https:", host: "localhost" }, URLSearchParams,
    setTimeout(fn, delay) { const handle = {fn, delay}; timers.add(handle); return handle; },
    clearTimeout(handle) { timers.delete(handle); }
  });
  const expire = () => [...timers].filter(t => t.delay >= 10000).forEach(t => t.fn());
  return { voice: window.samjhoVoice, sockets, tracks, ports, events, view, devices, expire };
}

test("a silent connection releases the microphone and allows a typed retry", async () => {
  const ui = setup();
  await ui.voice.start("en");
  ui.expire();
  assert.equal(ui.voice.active(), false);
  assert.ok(ui.tracks[0].stopped && ui.sockets[0].closed && ui.view.voiceEnd.hidden);
  assert.match(ui.view.status.textContent, /type/i);
});

test("a valid greeting disarms the initial deadline, each spoken prompt gets a new one", async () => {
  const ui = setup();
  await ui.voice.start("en");
  const ws = ui.sockets[0];
  ws.onmessage({data: new Int16Array([1, 2]).buffer});
  ui.expire();
  assert.equal(ui.voice.active(), true);
  ws.onmessage({data: JSON.stringify({type: "say", text: "Synthetic prompt"})});
  ui.expire();
  assert.equal(ui.voice.active(), false);
});

test("a service refusal unlocks the page even if close never arrives", async () => {
  const ui = setup();
  await ui.voice.start("en");
  const ev = { type: "case", case: "VOICE_UNAVAILABLE", detail: "Try typing." };
  ui.sockets[0].onmessage({data: JSON.stringify(ev)});
  assert.equal(ui.voice.active(), false);
  assert.ok(ui.tracks[0].stopped && ui.view.voiceEnd.hidden);
  assert.equal(ui.events[0].case, "VOICE_UNAVAILABLE");
});

test("old socket events and device removal cannot contaminate a new call", async () => {
  const ui = setup();
  await ui.voice.start("en");
  const old = ui.sockets[0].onmessage;
  const oldError = ui.sockets[0].onerror;
  await ui.voice.start("hi");
  old({data: JSON.stringify({type: "record"})});
  oldError();
  ui.tracks[0].ended?.();
  assert.equal(ui.events.length, 0);
  assert.equal(ui.voice.active(), true);
  ui.tracks[1].ended();
  assert.equal(ui.voice.active(), false);
});

test("a completed session never sends new mic samples while waiting for goodbye audio", async () => {
  const ui = setup();
  await ui.voice.start("en");
  ui.sockets[0].onmessage({data: JSON.stringify({type: "record"})});
  ui.ports[0].onmessage?.({data: new Int16Array([22, 22]).buffer});
  assert.ok(!ui.sockets[0].sent.includes(22));
  assert.equal(ui.voice.micOpen(), false);
});

test("a delayed denial after cancellation cannot reject the replacement session", async () => {
  const ui = setup();
  const original = ui.devices.getUserMedia;
  let deny;
  ui.devices.getUserMedia = () => new Promise((_resolve, reject) => { deny = reject; });
  const old = ui.voice.start("en");
  ui.voice.stop();
  ui.devices.getUserMedia = original;
  await ui.voice.start("en");
  deny(new Error("Synthetic denial"));
  await old;
  assert.equal(ui.voice.active(), true);
});
