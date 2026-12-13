// Run with node --test tests/browser_voice.test.cjs. No device, browser or network needed.
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { test } = require("node:test");
const { runInNewContext } = require("node:vm");
const code = readFileSync(join(__dirname, "..", "web", "voice.js"), "utf8");

function setup() {
  const sockets = [], tracks = [], ports = [], events = [], timers = new Set();
  const contexts = [];
  const eventsOn = { addEventListener(name, fn) { this[name] = fn; } };
  const view = { status: {}, voiceEnd: {...eventsOn}, resumeMic: {...eventsOn}, recNote: {} };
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
    constructor() { contexts.push(this); }
    state = "running";
    async resume() { this.state = "running"; this.onstatechange(); }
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
  const window = { ...eventsOn, samjhoHandleEvent: ev => events.push(ev) };
  const document = { ...eventsOn, getElementById: id => view[id] };
  runInNewContext(code, {
    window, document, navigator: {mediaDevices: devices},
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
  const tick = () => [...timers].filter(t => t.delay === 1500).forEach(t => {
    timers.delete(t);
    t.fn();
  });
  const frame = n => ports.at(-1).onmessage({data: new Int16Array([n]).buffer});
  const prompt = () => sockets.at(-1).onmessage({data: new Int16Array([1, 2]).buffer});
  const say = () => sockets.at(-1).onmessage({data: JSON.stringify({ type: "say", text: "Please try again." })});
  return { voice: window.samjhoVoice, sockets, tracks, ports, events, view, devices, expire,
    contexts, tick, frame, prompt, say, document, window };
}

async function listening() {
  const ui = setup();
  await ui.voice.start("en");
  ui.prompt();
  ui.contexts[0].currentTime += 1;
  ui.frame(31);
  assert.deepEqual(ui.sockets[0].sent, [31]);
  return ui;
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

test("an unclear reply pauses input until the new prompt and its echo tail have finished", async () => {
  const ui = await listening();
  const [ws] = ui.sockets;
  const button = ui.view.resumeMic;
  ws.onmessage({data: JSON.stringify({type: "heard", text: "Hmm"})});
  ui.frame(32);
  assert.ok(button.disabled && !button.hidden);
  await button.click();
  ui.say();
  ui.frame(33);
  ui.prompt();
  await button.click();
  ui.frame(34);
  ui.contexts[0].currentTime += 0.25;
  ui.frame(35);
  assert.equal(ui.tracks.length, 1);
  assert.equal(ui.voice.micOpen(), false);
  ui.contexts[0].currentTime += 0.5;
  ui.frame(36);
  assert.deepEqual(ws.sent, [31,0,0,0,0,36]);
  assert.ok(!button.disabled && ui.voice.micOpen());
  assert.match(ui.view.status.textContent, /Listening/);
});

test("Resume mic replaces the input once, keeps the socket and rejects stale events", async () => {
  const ui = await listening();
  const old = ui.ports[0].onmessage;
  const [track] = ui.tracks;
  const first = ui.view.resumeMic.click();
  await ui.view.resumeMic.click();
  await first;
  assert.ok(track.stopped);
  assert.equal(ui.tracks.length, 2);
  assert.equal(ui.ports[0].onmessage, null);
  track.ended();
  track.mute();
  old({data: new Int16Array([72]).buffer});
  ui.frame(73);
  assert.equal(ui.sockets.length, 1);
  assert.equal(ui.contexts.length, 1);
  assert.deepEqual(ui.sockets[0].sent, [31,73]);
  assert.equal(ui.voice.micOpen(), true);
});

test("missing worklet frames rebuild once, while a quiet room remains connected", async () => {
  const ui = await listening();
  for (let i=0; i<4; i++) {
    ui.frame(0);
    ui.tick();
  }
  assert.equal(ui.ports.length, 1);
  ui.say();
  ui.tick();
  ui.prompt();
  ui.tick();
  assert.equal(ui.ports.length, 1);
  ui.contexts[0].currentTime += 1;
  ui.tick();
  ui.tick();
  assert.equal(ui.ports.length, 2);
  assert.match(ui.view.status.textContent, /Resume mic/);
  assert.equal(ui.voice.micOpen(), false);
  ui.frame(52);
  assert.equal(ui.sockets[0].sent.at(-1), 52);
  assert.equal(ui.sockets.length, 1);
  assert.equal(ui.tracks.length, 1);
  assert.match(ui.view.status.textContent, /Listening/);
});

test("muted tracks send silence and unmute needs a live frame", async () => {
  const ui = await listening();
  ui.tracks[0].mute();
  ui.frame(41);
  ui.tick();
  ui.tick();
  assert.equal(ui.voice.micOpen(), false);
  assert.match(ui.view.status.textContent, /muted/);
  ui.tracks[0].unmute();
  assert.equal(ui.voice.micOpen(), false);
  ui.frame(42);
  assert.deepEqual(ui.sockets[0].sent,[31,0,42]);
  assert.equal(ui.voice.micOpen(),true);
});

test("returning to the tab wakes the audio clock but keeps the playback gate", async () => {
  const ui = await listening();
  ui.say();
  ui.prompt();
  const [context] = ui.contexts;
  ui.document.hidden = true;
  context.state = "suspended";
  context.onstatechange();
  assert.equal(ui.voice.micOpen(), false);
  assert.match(ui.view.status.textContent, /paused/);
  ui.document.hidden = false;
  ui.document.visibilitychange();
  assert.equal(context.state, "running");
  ui.frame(81);
  context.currentTime += 1;
  ui.frame(82);
  assert.deepEqual(ui.sockets[0].sent,[31,0,82]);
  assert.equal(ui.tracks.length,1);
});

test("cancelled reconnect stops a late device without touching the new session", async () => {
  const ui = await listening();
  const original = ui.devices.getUserMedia;
  let deliver;
  ui.devices.getUserMedia = () => new Promise(resolve => { deliver = resolve; });
  const retry = ui.view.resumeMic.click();
  ui.voice.stop("Session ended.");
  assert.ok(ui.view.resumeMic.hidden && ui.tracks[0].stopped);
  ui.devices.getUserMedia = original;
  await ui.voice.start("hi");
  deliver(await original());
  await retry;
  assert.ok(ui.tracks[2].stopped && !ui.tracks[1].stopped);
  assert.equal(ui.ports.length, 2);
  assert.equal(ui.sockets.length, 2);
});

test("a new prompt cancels an in-flight reattach and a closed socket cannot reopen", async () => {
  const ui = await listening();
  const retry = ui.view.resumeMic.click();
  ui.say();
  await retry;
  assert.ok(!ui.tracks[0].stopped && ui.tracks[1].stopped);
  assert.equal(ui.ports.length,1);
  ui.sockets[0].onclose();
  await ui.view.resumeMic.click();
  assert.equal(ui.voice.active(),false);
  assert.ok(ui.view.resumeMic.hidden && ui.tracks[0].stopped);
  assert.match(ui.view.status.textContent,/type instead/);
  assert.equal(ui.sockets.length,1);
});
