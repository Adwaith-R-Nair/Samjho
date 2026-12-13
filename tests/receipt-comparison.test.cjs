// Exercise the receipt page and its signature gate with an ephemeral test issuer.
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {generateKeyPairSync, sign, webcrypto} = require("node:crypto");
const {readFileSync} = require("node:fs");
const {join} = require("node:path");
const {runInNewContext} = require("node:vm");

const read = name => readFileSync(join(__dirname, "..", "web", name), "utf8");
const script = read("proof.js");
const html = read("proof.html");
const {publicKey, privateKey} = generateKeyPairSync("ed25519");
const key = Buffer.from(publicKey.export({format:"jwk"}).x, "base64url").toString("base64");
const a = {schema:2, language:"en", mode:"synthetic", before:4, after:5, seal:"a".repeat(64),
  decision:"declined", review_needed:true, sanctioned:50000, fee:1000, insurance:590,
  cash:48410, weekly:1095, weeks:52, total:56940};
const b = {...a, sanctioned:30000, fee:600, insurance:400, cash:29000, weekly:685, weeks:50,
  total:34250, decision:"given", review_needed:false};

function receipt(doc) {
  const message = "Samjho receipt v" + doc.schema + "\n" + JSON.stringify(doc, Object.keys(doc).sort());
  return JSON.stringify({document:doc, signature:sign(null, Buffer.from(message), privateKey).toString("base64")});
}

function page(available = true) {
  function element() {
    return {dataset:{}, classList:{toggle() {}}, setAttribute(k,v) { this[k] = v; }, focus() {}, replaceChildren() {}};
  }
  const view = Object.fromEntries([...html.matchAll(/ id="([^"]+)"/g)].map(m => [m[1],element()]));
  const events = {}, requests = [], writes = [];
  const ctx = {
    document:{getElementById:id => view[id], createElementNS:element, documentElement:element(), addEventListener() {}},
    window:{addEventListener(name,handler) { events[name] = handler; }}, location:{hash:""},
    sessionStorage:{getItem() {}, setItem(k,v) { writes.push([k,v]); }},
    TextEncoder, AbortController, atob, btoa, setTimeout, clearTimeout, crypto:webcrypto,
    async fetch(url, opts) {
      requests.push([url,opts.body]);
      return {ok:available, json:async () => ({key,mode:"temporary"})};
    }
  };
  runInNewContext(script, ctx);
  writes.length = 0; // Ignore the theme setting during page startup.
  return {view, requests, writes, events, open:ctx.openReceipt, raw:() => runInNewContext("JSON.stringify(original)",ctx),
    type(text) {
      view.reportedWeekly.value = text;
      view.reportedWeekly.oninput();
      return view.difference.textContent;
    }};
}

test("a reported five rupee increase adds 260 over the signed 52 weeks and never changes the refusal", async () => {
  const p = page(), v = p.view, original = receipt(a);
  await p.open(original);
  assert.equal(v.comparison.hidden,false);
  assert.equal(v.signedPayment.textContent,"Signed ₹1,095 × 52 weeks");
  v.tryMore.onclick();
  assert.equal(v.reportedWeekly.value,"1100");
  assert.equal(v.difference.textContent,"₹5 more per week · ₹260 more in total");
  assert.match(v.projection.textContent,/₹1,100 × 52 weeks = ₹57,200/);
  assert.equal(p.type("1096"),"₹1 more per week · ₹52 more in total");
  assert.equal(p.type("₹1,095"),"Exact weekly match");
  assert.equal(p.type("1094"),"₹1 less per week · ₹52 less in total");
  assert.equal(v.choice.textContent,"Declined");
  assert.equal(v.reviewStatus.textContent,"Needs a person");
  assert.equal(p.raw(),original);
  assert.deepEqual(p.requests,[["/api/receipt-key",undefined]]);
  assert.deepEqual(p.writes,[]);
});

test("another signed term and a legacy receipt use their own weeks, with no stale amount or inferred review", async () => {
  const p = page(), v = p.view;
  await p.open(receipt(a));
  p.type("1095");
  const {review_needed,...legacy} = {...b,schema:1};
  for (const doc of [b,legacy]) {
    await p.open(receipt(doc));
    assert.equal(v.reportedWeekly.value,"");
    assert.equal(v.difference.textContent,"");
    assert.equal(p.type("690"),"₹5 more per week · ₹250 more in total");
    assert.equal(p.type("685"),"Exact weekly match");
    assert.equal(v.reviewStatus.textContent, doc.schema === 2 ? "Clear" : "Review status unavailable");
  }
  p.events.pagehide();
  assert.equal(v.reportedWeekly.value,"");
  assert.equal(v.projection.textContent,"");
});

test("a malformed amount never produces a rounded, partial or stale comparison", async () => {
  const p = page(), v = p.view;
  await p.open(receipt(a));
  for (const input of ["0","-1","+1095","1095.0","1e3","1,09,5","₹","1 095","1095 and 1100","100000000","1,000,000"]) {
    p.type("1,100");
    assert.match(p.type(input),/whole rupees/);
    assert.equal(v.reportedWeekly["aria-invalid"],"true");
    assert.doesNotMatch(v.projection.textContent,/weeks/);
  }
  assert.equal(p.type(""),"");
  assert.equal(v.reportedWeekly["aria-invalid"],"false");
  assert.equal(p.type("₹ 1,00,000"),"₹98,905 more per week · ₹51,43,060 more in total");
});

test("the comparison disappears on edit or verification failure and resets when restored", async () => {
  const p = page(), v = p.view;
  await p.open(receipt(a));
  for (const button of [v.change,v.changeReview]) {
    p.type("1000");
    const checking = button.onclick();
    assert.equal(v.comparison.hidden,true);
    assert.equal(v.reportedWeekly.value,"");
    await checking;
    assert.equal(v.proof.dataset.state,"edited");
    assert.equal(v.projection.textContent,"");
    await v.restore.onclick();
    assert.equal(v.comparison.hidden,false);
    assert.equal(v.difference.textContent,"");
  }
  const tampered = JSON.parse(receipt(a));
  tampered.document.decision = "given";
  for (const bad of [JSON.stringify(tampered),"{}"]) {
    await p.open(bad);
    assert.equal(v.comparison.hidden,true);
    assert.equal(v.signedPayment.textContent,"");
    assert.equal(p.type("1100"),"");
  }
  const offline = page(false);
  await offline.open(receipt(a));
  assert.equal(offline.view.proof.dataset.state,"unavailable");
  assert.equal(offline.view.comparison.hidden,true);
});
