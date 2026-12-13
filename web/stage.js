"use strict";

// Static voice illustration. No microphone or audio is used.
for (let i = 0; i <= 142; i++) {
  const x = 5 * i + 5;
  const amplitude = 4 + 61 * Math.pow(Math.sin(Math.PI * i / 142), 1.3) *
    (.42 + .58 * Math.pow(Math.cos(i / 8), 2)) * (.78 + .22 * Math.sin(i * 3.7));
  const line = document.createElementNS($("soundprint").namespaceURI, "path");
  line.setAttribute("d", "M" + x + " " + (73 - amplitude) + " v" + amplitude * 2);
  line.setAttribute("stroke", i < 60 ? "var(--cyan)" : i < 87 ? "var(--violet)" : "var(--rose)");
  line.setAttribute("stroke-width", 2.5);
  line.setAttribute("stroke-linecap", "round");
  $("soundprint").append(line);
}

const phaseNames = {consent:"Permission to start", explain:"Loan explanation", teachback:"In her words",
  check:"Checking a fact", alone:"Privacy check", private:"Private question", final_consent:"Loan decision", done:"Sealed"};
// Recall credit and an exact answer are different. Keep the original event for the record.
function checkState(ev) {
  if (ev?.status === "green" && Number.isFinite(ev.expected) && Number.isFinite(ev.said) &&
      ev.expected !== ev.said) return "almost";
  return ev?.status || "grey";
}
const checkOrder = ["red","amber","unclear","almost","green"];
const priority = ev => checkOrder.concat("grey").indexOf(checkState(ev));
const credited = state => state === "green" || state === "almost";
const grades = {green:"Right", almost:"Almost", red:"Mismatch", amber:"Recheck", grey:"Waiting", unclear:"Unclear"};
const money = n => typeof n === "number" ? "₹" + n.toLocaleString("en-IN") : n;
const mask = text => String(text).replace(/(?:\+?91[ -]?|0)?[6-9]\d{4}[ -]?\d{5}\b/g, "[mobile hidden]");
let session = "", watch = "", socket, record, current = "", kind = "";
let results = {}, first = {}, flags = new Set(), selected, turns, step = 0, timer;
const rows = new Map();
const language = () => $("language").value;
const classicExamples = Array.from($("scenario").options);
function setLanguage() {
  const ml = language() === "ml";
  $("scope").textContent = ml ? "Malayalam pilot · One fact at a time" :
    $("mlOption").disabled ? "Typed statement · Hindi or English" : "Loan teach-back · Hindi, English, Malayalam";
  $("reply").lang = language();
  $("reply").placeholder = ml ? "നിങ്ങളുടെ മറുപടി" : language() === "hi" ? "आपका जवाब / Your reply" : "Your reply";
  if (ml) $("scenario").replaceChildren(new Option("Corrects the payout, then says no","malayalam"));
  else if ($("scenario").value === "malayalam") $("scenario").replaceChildren(...classicExamples);
}
$("language").onchange = setLanguage;
const requestedLang = new URLSearchParams(location.search).get("lang");
if (["hi","en","ml"].includes(requestedLang)) $("language").value = requestedLang;
setLanguage();

// The five marks project check results only.
const sealMarks = {green:"✓", almost:"≈", red:"≠", amber:"?", unclear:"?"};
const shortFact = {cash_in_hand:"Cash", deductions:"Cuts", instalment:"Payment", frequency:"When", total:"Total"};
function makeSeal(fact, number) {
  const item = el("li", "");
  const stamp = el("span", "", "stamp");
  stamp.setAttribute("aria-hidden", "true");
  const svg = document.createElementNS($("soundprint").namespaceURI, "svg");
  svg.setAttribute("viewBox", "-40 -40 80 80");
  for (let angle = 0; angle < 180; angle += 15) {
    const ring = document.createElementNS(svg.namespaceURI, "ellipse");
    ring.setAttribute("rx", 24);
    ring.setAttribute("ry", 38);
    ring.setAttribute("transform", "rotate(" + angle + ")");
    svg.append(ring);
  }
  const mark = el("b", "");
  stamp.append(svg, mark);
  const caption = el("span", "");
  item.append(stamp, el("strong", labels[fact], "full-name"), el("strong", shortFact[fact], "short-name"), caption);
  $("factSeals").append(item);
  return state => {
    if (item.className === state) return;
    item.className = state;
    mark.textContent = sealMarks[state] || number;
    caption.textContent = grades[state];
  };
}

for (const [fact, title] of Object.entries(labels)) {
  const li = el("li", "");
  const button = el("button", "");
  const name = el("span", title);
  const reading = el("span", "", "reading");
  const badge = el("span", "Waiting", "badge");
  name.append(reading);
  button.append(el("span", "0" + (rows.size + 1), "idx"), name, badge);
  button.onclick = () => explain(fact);
  li.append(button);
  $("checks").append(li);
  rows.set(fact, {button, reading, badge, seal:makeSeal(fact, "0" + (rows.size + 1))});
}

function explain(fact) {
  selected = fact;
  const ev = results[fact];
  for (const [key, row] of rows) row.button.setAttribute("aria-pressed", String(key === fact));
  let rule = "Waiting for an answer. The first and latest checks will appear here.";
  if (ev) {
    const threshold = ev.tolerance ? "within " + Math.round(100 * ev.tolerance) + "%" : "exact schedule";
    const expected = ev.expected == null ? "" : "Loan terms: " + money(ev.expected) + " (" + threshold + "). ";
    const result = checkState(ev) === "almost" ? "Almost correct, within recall tolerance" :
      ev.reason || "Matches the loan";
    rule = expected + result[0].toUpperCase() + result.slice(1) + ". First answer: " + grades[first[fact]] + ". Re-explanations: " + ev.round + ".";
  }
  $("why").replaceChildren(el("strong", labels[fact]), document.createTextNode(rule));
}

function refreshFacts() {
  let right = 0;
  for (const [fact,row] of rows) {
    const ev = results[fact];
    const state = checkState(ev);
    right += Number(credited(state));
    row.seal(state);
    row.badge.textContent = grades[state];
    row.badge.className = "badge " + state;
    const was = first[fact] && first[fact] !== state ? grades[first[fact]] + " → " : "";
    row.reading.textContent = was + (ev?.said == null ? "" : money(ev.said));
  }
  $("score").textContent = right + " / 5";
  $("first").textContent = Object.keys(first).length ?
    Object.values(first).filter(credited).length + " / 5 within tolerance on first try" : "Waiting for her first answer";
  if (selected) explain(selected);
  paintChecks();
}

// Pass only the five check states to the illustration. A decision has no grade.
function paintChecks() {
  const keys = [...rows.keys()];
  const states = keys.map(key => checkState(results[key]));
  const choice = current === "final_consent";
  const privateTurn = current === "private";
  let label = "In conversation";
  let active = -1;
  if (choice) label = "Her choice · Yes, no or later";
  else if (privateTurn) label = "Private response";
  else if (current === "done") label = "Conversation complete";
  else if (current === "unavailable") label = "Session unavailable";
  else {
    for (const grade of checkOrder) {
      active = states.indexOf(grade);
      if (active >= 0) break;
    }
    if (active >= 0) {
      const grade = states[active];
      if (grade === "green") {
        const count = states.filter(s => s === "green").length;
        label = count === 5 ? "All five facts match" : count + " of 5 facts matched";
      } else if (grade === "almost") {
        const key = keys[active];
        label = labels[key] + " · Almost correct · " + money(results[key].expected) + " exact";
      } else label = labels[keys[active]] + " · " + grades[grade];
    } else if (current) label = phaseNames[current] || label;
  }
  if ($("inkCaption").textContent !== label) $("inkCaption").textContent = label;
  $("voiceArt").dataset.tone = states[active] || "neutral";
  if (typeof stageInk === "function") stageInk(states, keys.map(key => first[key]), active);
}

function clearEvidence() {
  current = "";
  record = null;
  flags.clear();
  results = {};
  first = {};
  selected = "";
  $("checks").querySelectorAll("button").forEach(b => b.removeAttribute("aria-pressed"));
  $("dialogue").replaceChildren();
  $("why").textContent = "Select a fact after she answers to see how the rules checked it.";
  for (const id of ["flags","verification","latency","status"]) $(id).textContent = "";
  refreshFacts();
}

function start(mode, title) {
  window.samjhoRehearsal?.start(mode, language());
  notice();
  clearEvidence();
  kind = mode;
  show("start", false);
  show("langBox", false);
  show("loanTools", false);
  show("outcome", false);
  show("running");
  $("voiceArt").prepend($("stageField").parentElement);
  show("focusView");
  $("mode").textContent = title;
  $("phase").textContent = "Starting...";
  show("player", mode === "example");
  show("answer", mode === "typed");
  show("hang", mode === "typed" || mode === "phone");
  $("hang").disabled = true;
  $("hang").textContent = mode === "typed" ? "End session" : "End call";
  show("reset", mode === "example");
}

function finish(message) {
  clearTimeout(timer);
  for (const id of ["answer","hang","player","voiceEnd"]) show(id, false);
  show("reset");
  $("status").textContent = message;
  stopSignal();
}

function fail(error) {
  finish("");
  current = "unavailable";
  paintChecks();
  $("phase").textContent = "Session unavailable";
  notice(error.message || String(error));
}

function line(ev) {
  const hers = ev.type === "heard";
  if (hers) $("dialogue").replaceChildren();
  let article = $("dialogue").lastElementChild;
  if (!article || article.dataset.speaker !== ev.type) {
    article = el("article", "");
    article.dataset.speaker = ev.type;
    article.append(el("strong", hers ? "Borrower" : "Samjho", "eyebrow" + (hers ? " her" : "")));
    $("dialogue").append(article);
  }
  const hidden = hers && current === "private";
  const text = hidden ? "Private response hidden" : mask(ev.text);
  const p = el("p", text);
  // In the English walkthrough, the example borrower still answers in Hindi.
  p.lang = hidden ? "en" : hers && kind === "example" && /[\u0900-\u097f]/.test(text) ? "hi" : language();
  article.append(p);
  if (!hers && language() !== "en" && ev.en) article.append(el("p",mask(ev.en),"gloss"));
  fitDialogue();
}

function fitDialogue() {
  const log = $("dialogue");
  log.classList.remove("compact", "dense");
  // The arrival animation translates the last article by four pixels.
  if (log.scrollHeight > log.clientHeight + 4) log.classList.add("compact");
  if (!$("factSeals").hidden && log.scrollHeight > log.clientHeight + 4) log.classList.add("dense");
  // A manual walkthrough starts at the beginning of each exchange. Live captions follow speech.
  log.scrollTop = kind === "example" ? 0 : log.scrollHeight;
  captionNavigation();
}

function captionNavigation() {
  if ($("factSeals").hidden) return show("moreLines", false);
  const log = $("dialogue");
  const overflow = log.scrollHeight - log.clientHeight;
  const more = overflow > 4;
  show("moreLines", more);
  const label = log.scrollTop + 1 < overflow ? "More lines ↓" : "First lines ↑";
  if (more && $("moreLines").textContent !== label) $("moreLines").textContent = label;
}
$("dialogue").addEventListener("scroll", captionNavigation);
$("dialogue").addEventListener("animationend", captionNavigation);
if (window.ResizeObserver) new ResizeObserver(captionNavigation).observe($("dialogue"));
$("moreLines").onclick = () => {
  // Let the audience finish reading a long bilingual example at their own pace.
  if (kind === "example") {
    clearTimeout(timer);
    $("pause").textContent = "Play";
  }
  const log = $("dialogue");
  log.scrollTop = log.scrollTop + log.clientHeight + 1 < log.scrollHeight ?
    log.scrollTop + log.clientHeight * .8 : 0;
};
window.addEventListener("resize", () => {
  if (!$("factSeals").hidden && !$("running").hidden) fitDialogue();
});

// Reuse live browser audio levels. A phone call, typed reply or example has no analyser here.
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
const signal = $("signal").querySelector("path");
let signalFrame;
function stopSignal() {
  cancelAnimationFrame(signalFrame);
  $("signal").setAttribute("hidden", "");
  signal.removeAttribute("d");
}
function syncSignal() {
  stopSignal();
  if (kind !== "mic" || $("factSeals").hidden || $("running").hidden || reduceMotion.matches ||
      document.hidden || !window.samjhoVoice.active()) return;
  const bins = new Uint8Array(240);
  let last = 0;
  function draw(now) {
    if (!window.samjhoVoice.active()) return stopSignal();
    signalFrame = requestAnimationFrame(draw);
    if (now - last < 40) return;
    last = now;
    const voice = window.samjhoVoice;
    const speaker = voice.micOpen() ? "her" : "samjho";
    const node = voice.analysers()?.[speaker];
    if ($("signal").dataset.speaker !== speaker) $("signal").dataset.speaker = speaker;
    if (!node) return;
    node.getByteFrequencyData(bins);
    let bars = "";
    for (let i = 0; i < bins.length; i += 6) {
      const amplitude = Math.round(Math.max(...bins.subarray(i, i + 6)) / 16);
      bars += "M" + (i + 3) + " " + (18 - amplitude) + "v" + 2 * amplitude;
    }
    signal.setAttribute("d", bars);
    $("signal").removeAttribute("hidden");
  }
  signalFrame = requestAnimationFrame(draw);
}
reduceMotion.addEventListener("change", syncSignal);
document.addEventListener("visibilitychange", syncSignal);

function focusView(on) {
  document.body.classList.toggle("focus-mode", on);
  show("factSeals", on);
  $("focusLabel").textContent = on ? "Exit focus" : "Focus view";
  $("focusView").title = on ? "Return to the full view (Esc)" : "Project this exchange and five checks";
  if (!$("running").hidden) fitDialogue();
  syncSignal();
  if (document.activeElement === $("focusView")) window.scrollTo(0, 0);
  else document.activeElement?.scrollIntoView({block:"nearest"});
}
$("focusView").onclick = () => focusView($("factSeals").hidden);
document.addEventListener("keydown", e => {
  if (e.key === "Escape" && !e.isComposing && !$("factSeals").hidden) focusView(false);
});

function receive(ev) {
  if (ev.type === "say" || ev.type === "heard") line(ev);
  if (ev.type === "latency") {
    $("latency").textContent = (ev.ms / 1000).toFixed(2) + " s reply";
    window.samjhoRehearsal?.latency(ev.ms);
  }
  if (ev.type === "state") {
    current = ev.state;
    $("phase").textContent = phaseNames[current] || current;
    paintChecks();
  }
  if (ev.type === "fact") {
    first[ev.fact] ??= checkState(ev);
    results[ev.fact] = ev;
    if (!selected || ev.round || priority(ev) < priority(results[selected])) selected = ev.fact;
    refreshFacts();
  }
  if (ev.type === "case") {
    if (ev.case === "VOICE_UNAVAILABLE" && record) return notice(ev.detail);
    if (!caseNames[ev.case]) return fail(new Error(ev.case === "WATCH_UNKNOWN" ? "Could not follow the call." : ev.detail));
    flags.add(caseNames[ev.case]);
    $("flags").textContent = [...flags].join(" · ");
    if (ev.case === "HOLD_REVIEW") {
      const reply = $("dialogue").querySelector('[data-speaker="heard"] p');
      if (reply) {
        reply.textContent = "Private response hidden";
        reply.lang = "en";
        fitDialogue();
      }
    }
  }
  if (ev.type === "call") {
    if (ev.status === "not_answered") return fail(new Error("No answer. Start a new session to try again."));
    if (!record) $("status").textContent = ({ringing:"Ringing " + (ev.to || ""),connected:"Connected",ended:"Sealing..."})[ev.status] || "";
  }
  if (ev.type === "record") complete(ev.record,ev.receipt);
}
window.samjhoHandleEvent = receive;

function complete(rec,receipt) {
  window.samjhoRehearsal?.record();
  const followOutcome = document.activeElement === document.body || $("running").contains(document.activeElement) ||
    document.activeElement === $("focusView");
  record = rec;
  finish("");
  show("running",false);
  show("outcome");
  $("phase").textContent = "Record sealed";
  $("decision").textContent = decisions[rec.consent] || "Incomplete";
  const statementHash = rec.entries[0]?.kfs_sha256;
  show("statementSeal",Boolean(statementHash));
  $("statementSeal").textContent = statementHash ? "Statement hash · " + statementHash.slice(0,12) : "";
  const example = kind === "example";
  const seeded = example && rec.language !== "ml";
  $("reviewLink").href = example && !seeded ? "/lender" : "/lender#" + (seeded ? $("scenario").value : rec.session_id);
  $("reviewLink").textContent = seeded ? "Review matching example" : example ? "Browse review queue" : "Open in review queue";
  show("ticket",Boolean(receipt));
  $("ticketHelp").textContent = receipt ? "Verify the signed summary without sharing the transcript." :
    "Signing unavailable. You can still check the record below.";
  $("ticket").onclick = () => {
    const data = JSON.stringify(receipt);
    if (stored("samjho_receipt",data) === data) location.assign("/proof#latest");
    else {
      download(receipt,"receipt");
      $("ticketHelp").textContent = "Tab storage blocked. Open the downloaded file in Check a saved receipt below.";
    }
  };
  const review = receipt?.document?.schema === 2 ? receipt.document.review_needed : undefined;
  const status = typeof review === "boolean" ? (review ? "Needs a person" : "Clear") : "Review status unavailable";
  $("reason").textContent = rec.right_first_answer + "/5 within tolerance at first, " + rec.right_after_samjho +
    "/5 after Samjho. At close · " + status + (rec.questions_for_lender?.length ? " · Open questions" : "");
  $("digest").textContent = "SHA-256  " + rec.seal_sha256;
  $("verify").disabled = $("edit").disabled = false;
  $("proofNote").textContent = rec.entries.length + " linked entries. Verify the original or change a word in a disposable copy.";
  if (followOutcome) $("decision").focus();
}

async function verify(edit) {
  const original = record;
  const copy = JSON.parse(JSON.stringify(record));
  if (edit) {
    const heard = copy.entries.find(e => e.kind === "heard");
    if (heard) heard.text = heard.text.replace(/\S+/, word => word.toLowerCase() === "no" ? "yes" : "no");
    else copy.consent = "changed";
  }
  $("verification").textContent = "Checking...";
  $("verification").className = "";
  $("verify").disabled = $("edit").disabled = true;
  notice();
  try {
    const {valid} = await api("/api/verify",copy);
    if (record !== original) return;
    $("verification").textContent = (edit ? "Copy · " : "Original · ") + (valid ? "VALID" : "TAMPERED");
    $("verification").className = valid ? "valid" : "red";
    $("proofNote").textContent = edit ? "Only a copy was changed. The original and its download are untouched." :
      "Checked the chain and summary. This cannot prove identity or the accuracy of speech recognition.";
  } catch (err) {
    if (record === original) { notice(err.message); $("verification").textContent = "Check unavailable"; }
  } finally {
    if (record === original) $("verify").disabled = $("edit").disabled = false;
  }
}
$("verify").onclick = () => verify(false);
$("edit").onclick = () => verify(true);
$("save").onclick = () => download(record,"record-" + record.session_id);
function download(data,name) {
  const href = URL.createObjectURL(new Blob([JSON.stringify(data,null,2)], {type:"application/json"}));
  const link = el("a","");
  link.href = href;
  link.download = "samjho-" + name + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(href),1000);
}

$("type").onclick = async () => {
  start("typed","Live test · Typed");
  $("reply").disabled = true;
  try {
    const data = await api("/api/text/start",{lang:language(),loan:loanKey()});
    session = data.session_id;
    data.events.forEach(receive);
    $("reply").disabled = $("hang").disabled = false;
    $("reply").focus();
  } catch (err) { fail(err); }
};

async function typed(end) {
  if ($("reply").disabled) return;
  $("reply").disabled = $("hang").disabled = true;
  notice();
  try {
    const data = await api(end ? "/api/text/end" : "/api/text/say",{session_id:session,text:$("reply").value});
    $("reply").value = "";
    data.events.forEach(receive);
    if (data.done && !record) fail(new Error("Session closed. No record arrived."));
  } catch (err) {
    if (err.status === 404) fail(err);
    else notice(err.status === 422 ? err.message : "Reply could not be confirmed. Check your connection before trying again.");
  } finally {
    $("reply").disabled = $("hang").disabled = false;
    if (!record) $("reply").focus();
  }
}
$("answer").onsubmit = e => {e.preventDefault(); if ($("reply").value.trim()) typed(false);};

$("mic").onclick = async () => {
  start("mic","Live test · Mic");
  try {
    await window.samjhoVoice.start(language(),loanKey());
    syncSignal();
  }
  catch {
    window.samjhoVoice.stop();
    fail(new Error("Microphone unavailable. Check browser permission or start a typed session."));
  }
};
new MutationObserver(() => {
  if (kind === "mic" && $("voiceEnd").hidden && !window.samjhoVoice.active()) show("reset");
}).observe($("status"),{childList:true});

$("call").onclick = () => {
  $("access").value = access;
  $("dial").showModal();
};
$("cancel").onclick = () => $("dial").close();
$("dial").onclose = () => { $("number").value = ""; $("consent").checked = false; $("access").value = ""; };
$("alias").onchange = () => {
  $("number").setCustomValidity("");
  $("number").disabled = $("alias").checked;
  show("numberBox",!$("alias").checked);
};
$("dialForm").onsubmit = async e => {
  e.preventDefault();
  let phone = $("alias").checked ? "demo" : $("number").value.replace(/[ -]/g,"");
  if (/^[6-9]\d{9}$/.test(phone)) phone = "+91" + phone;
  if (!$("alias").checked && !/^\+91[6-9]\d{9}$/.test(phone)) {
    $("number").setCustomValidity("Enter a 10-digit Indian mobile.");
    $("number").reportValidity();
    return;
  }
  access = $("access").value;
  $("number").value = "";
  $("dial").close();
  start("phone","Live test · Phone");
  try {
    const request = api("/api/call",{phone,lang:language(),loan:loanKey(),k:access,consent:true,record:false});
    phone = "";
    const data = await request;
    stored("samjho_k",access);
    watch = data.watch_id;
    $("hang").disabled = false;
    $("status").textContent = "Calling " + data.to;
    const scheme = location.protocol === "https:" ? "wss:" : "ws:";
    socket = new WebSocket(scheme + "//" + location.host + "/ws/watch?id=" + encodeURIComponent(watch));
    socket.onmessage = msg => receive(JSON.parse(msg.data));
    socket.onclose = () => {
      if (!record && !$("reset").hidden) return;
      if (!record) {
        notice("Lost the call view. No record arrived. The phone may still be connected.");
        show("reset");
      }
    };
  } catch (err) { fail(err); }
};
$("number").oninput = () => $("number").setCustomValidity("");
$("hang").onclick = async () => {
  if (kind === "typed") return typed(true);
  $("hang").disabled = true;
  $("status").textContent = "Sealing...";
  try { await api("/api/call/end",{watch_id:watch}); }
  catch (err) { if (!record) { notice(err.message); $("hang").disabled = false; } }
};

function renderTurn(index, autoplay) {
  clearTimeout(timer);
  step = Math.min(turns.length-1, Math.max(0,index));
  clearEvidence();
  for (let n = 0; n <= step; n++) turns[n].forEach(receive);
  $("progress").max = turns.length;
  $("progress").value = step + 1;
  $("prev").disabled = step === 0;
  $("pause").textContent = autoplay ? "Pause" : "Play";
  $("status").textContent = "Synthetic example · Turn " + (step + 1) + " of " + turns.length;
  if (autoplay && !record) timer = setTimeout(() => renderTurn(step + 1,true), 4500);
}
$("play").onclick = async () => {
  $("start").inert = true;
  $("play").textContent = "Loading...";
  try {
    const data = await api("/api/example/" + $("scenario").value + "?lang=" + language());
    turns = data.turns;
    start("example","Synthetic · Example");
    renderTurn(0,true);
  } catch (err) { notice(err.message); }
  finally { $("start").inert = false; $("play").textContent = "Play example"; }
};
$("prev").onclick = () => renderTurn(step-1,false);
$("next").onclick = () => renderTurn(step+1,false);
$("pause").onclick = () => renderTurn(step,$("pause").textContent === "Play");
$("skip").onclick = () => renderTurn(turns.length-1,false);
$("reset").onclick = () => location.reload();
api("/api/status").then(data => {
  $("call").disabled = !data.phone.ready;
  setLoanAvailability(data.voice.ready, data.access_required);
  $("masked").textContent = data.demo_phone.to;
  show("aliasBox",data.demo_phone.ready);
  show("keyBox",data.access_required);
  $("availability").textContent = data.phone.ready ? "Phone calls require consent. Audio recording is off." :
    data.voice.ready ? "Phone calls are off. Both samples support the mic." : "Voice is offline. Typing and examples work without keys.";
}).catch(() => { $("availability").textContent = "Cannot check voice services. Reload to retry."; });
