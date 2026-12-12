// Offline stage rehearsal checks. No microphone or phone connection.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const { runInNewContext } = require("node:vm");
const code = readFileSync(join(__dirname, "..", "web", "rehearsal.js"), "utf8");

function open(storage = new Map()) {
  const view = {};
  const env = {
    window: {},
    $: id => view[id] ??= {},
    sessionStorage: {
      setItem: (k, v) => storage.set(k, v),
      getItem: k => storage.get(k),
      removeItem: k => storage.delete(k)
    }
  };
  runInNewContext(code, env);
  function set(control, value) {
    Object.assign(control, typeof value === "string" ? {value} : {checked:value});
    control.onchange();
  }
  return { ...env.window.samjhoRehearsal, view, storage,
    enable: () => set(view.countAttempts, true),
    mark: value => set(view.attemptMark, value),
    totals: () => view.attemptTotals.textContent };
}

test("off by default and excludes examples and typing even when enabled", () => {
  const a = open();
  a.start("phone","en");
  assert.equal(a.storage.size, 0);
  a.enable();
  for (const mode of ["example","typed"]) {
    a.start(mode,"hi");
    a.record();
    a.latency(42);
  }
  assert.match(a.totals(), /No attempts/);
  assert.equal(a.view.attemptMark.disabled, true);
  a.start("phone","en");
  a.start("example","en");
  a.record();
  a.latency(200);
  assert.match(a.totals(), /1 attempt · 0 records received .*unavailable/);
});

test("a denied mic, retry and unanswered phone all stay counted, independent of choice", () => {
  const a = open();
  a.enable();
  a.start("mic","hi");
  a.mark("failed");
  a.start("mic","hi");
  a.record();
  a.record();
  a.mark("assisted");
  a.mark("unaided");
  a.start("phone","hi");
  a.start("mic","ml");
  assert.match(a.totals(), /Mic · Hindi · 2 attempts · 1 record received · 1 unaided · 0 assisted · 1 failed · 0 unknown/);
  assert.match(a.totals(), /Phone · Hindi · 1 attempt · 0 records received .*1 unknown/);
  assert.match(a.totals(), /Mic · Malayalam · 1 attempt/);
});

test("only reported reply latencies count and clearing resets the tab", () => {
  const a = open();
  a.enable();
  a.start("phone","en");
  for (const bad of [-1, null, Infinity, NaN, "voice"]) a.latency(bad);
  assert.match(a.totals(), /unavailable/);
  for (const ms of [850, 1300, 620]) a.latency(ms);
  const reload = open(a.storage);
  assert.match(reload.totals(), /1300 ms/);
  assert.equal(reload.view.attemptMark.disabled, true);
  reload.start("phone","en");
  assert.match(reload.totals(), /2 attempts/);
  reload.view.clearAttempts.onclick();
  assert.equal(a.storage.size, 0);
  reload.record();
  assert.match(reload.totals(), /No attempts/);
  assert.equal(reload.view.countAttempts.checked, false);
});

test("blocked storage does not prevent a rehearsal or pretend reload will work", () => {
  const a = open(null);
  a.enable();
  a.start("phone","en");
  a.mark("failed");
  assert.match(a.totals(), /1 failed/);
  assert.equal(a.view.rehearsalWarning.hidden, false);
});
