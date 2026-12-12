// Samjho UI. Two views: the landing (the story and the four start options) and the live session (voice-note
// transcript, five facts on the rings of her print, the sealed record). Every channel (text, browser voice,
// phone, replay) emits the same events and renders through handleEvent(). Visuals: web/js/landing.js (the
// print and the story) and web/js/livefx.js (rings, leaders, the number effect, the seal).

const $ = (id) => document.getElementById(id);
const STATUS_TEXT = {
  green: "Understood",
  amber: "Close, not exact",
  red: "Not what the loan says",
  grey: "Not said yet",
  unclear: "Lender will call to explain",
};
const FIRST_TEXT = {
  green: "understood",
  amber: "close, not exact",
  red: "not what the loan says",
  grey: "not said",
  "not asked": "not asked",
};
const FACT_KEYS = ["cash_in_hand", "deductions", "instalment", "frequency", "total"];
const FACT_NAMES = {
  cash_in_hand: "Cash in hand",
  deductions: "Deductions",
  instalment: "Instalment",
  frequency: "How often",
  total: "Total to repay",
};
const STAGES = {
  consent: "Asking to start",
  explain: "Explaining the loan",
  teachback: "She explains it back",
  check: "Explaining again what she missed",
  alone: "Checking she can talk privately",
  private: "A private question",
  final_consent: "Her final consent",
  done: "Sealed",
};
const CASES = {
  HOLD_REVIEW: { cls: "hold", text: () => "Held for the grievance officer: she reported a demand for extra money." },
  CALLBACK: { cls: "callback", text: (ev) => "Callback booked: " + (ev.detail || "") },
  AFFORDABILITY_REVIEW: { cls: "hold", text: (ev) => "Affordability review for the credit team: " + (ev.detail || "") },
  PLAN_CHANGE_REQUEST: { cls: "callback", text: (ev) => "Plan change asked: " + (ev.detail || "") },
};
const MODE_TITLE = { browser: "Talking in the browser", phone: "Phone call", text: "Typing", replay: "Replay" };
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

let sessionId = null;
let mode = null;
const S = { facts: {}, latencies: [], cases: [], awaitingReply: false, turnNote: null, pendingMs: null, bulk: false, bulkT: 0, revealRun: 0 };

function lang() {
  return document.querySelector('input[name="lang"]:checked').value;
}

function fmt(value) {
  if (typeof value === "number") return "Rs " + Math.round(value).toLocaleString("en-IN");
  return value ?? "";
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
}
const isHindi = (s) => /[ऀ-ॿ]/.test(s || "");

// ---------------------------------------------------------------- the conversation, as voice notes
function addNote(who, text, en) {
  const typed = mode === "text";
  const li = document.createElement("li");
  li.className = `note ${who === "bot" ? "s" : "h"}${typed ? " typed" : ""}`;
  li.innerHTML =
    '<div class="note-head"><span class="who"></span><span class="meta"></span></div><p class="note-text"></p>' +
    (en ? '<p class="note-en"></p>' : "") +
    (typed ? '<span class="tag"></span>' : "");
  li.querySelector(".who").textContent = who === "bot" ? "Samjho" : "Her";
  const p = li.querySelector(".note-text");
  p.textContent = text;
  if (isHindi(text)) p.lang = "hi";
  if (en) li.querySelector(".note-en").textContent = en;
  if (typed) li.querySelector(".tag").textContent = who === "bot" ? "Text reply, no audio in typing mode" : "Typed";
  $("transcript").appendChild(li);
  const convo = li.closest(".convo");
  // Wide screens scroll the conversation column; phones scroll the page to the newest note, except while a
  // checked figure is playing on the print (web/js/livefx.js returns to the conversation afterwards).
  if (innerWidth >= 1000) convo.scrollTo({ top: convo.scrollHeight, behavior: S.bulk || reducedMotion ? "auto" : "smooth" });
  else if (!S.bulk && !window.samjhoFx?.busy()) showLatestNote();
  // Voice notes arrive on a spring from their speaker's side.
  if (window.gsap && !reducedMotion && !S.bulk) {
    const fromLeft = who === "bot";
    gsap.fromTo(li, { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.35, ease: "power2.out" });
    gsap.fromTo(
      li,
      { x: fromLeft ? -36 : 36, y: 16, scale: 0.92, transformOrigin: fromLeft ? "0% 100%" : "100% 100%" },
      { x: 0, y: 0, scale: 1, duration: 1.1, ease: "elastic.out(1, 0.62)", clearProps: "transform" },
    );
  }
  return li;
}

// Phones: bring the newest note's bottom into view, above the sticky answer box.
function showLatestNote() {
  const li = $("transcript").lastElementChild;
  if (!li || innerWidth >= 1000 || document.body.dataset.view !== "live") return;
  const r = li.getBoundingClientRect();
  const room = $("say").hidden ? 24 : 96;
  if (r.bottom <= innerHeight - room && r.top >= 64) return;
  const y = scrollY + r.bottom - innerHeight + room;
  if (window.samjhoStage?.pageTo) window.samjhoStage.pageTo(y);
  else scrollTo({ top: y, behavior: reducedMotion ? "auto" : "smooth" });
}
window.samjhoShowLatestNote = showLatestNote;

function note(text, kind = "", badge = null, label = null) {
  const p = document.createElement("p");
  p.className = `event ${kind}${badge === "hold" ? " is-hold" : ""}`;
  if (badge) {
    const b = document.createElement("span");
    b.className = `case-badge ${badge}`;
    b.textContent = label || (badge === "hold" ? "HOLD_REVIEW" : "CALLBACK");
    p.appendChild(b);
  }
  p.appendChild(document.createTextNode(text));
  $("events").appendChild(p);
}

// ---------------------------------------------------------------- status line
function setStatus(text) {
  $("status").textContent = text;
}
function setStage(state) {
  $("stageText").textContent = STAGES[state] || "Starting";
}
function setPill(kind) {
  $("pill").className = `pill is-${kind}`;
  $("pillText").textContent = { sealed: "SEALED", replay: "REPLAY", ended: "ENDED" }[kind] || "LIVE";
}
function setReply(ms) {
  S.latencies.push(ms);
  const sorted = [...S.latencies].sort((a, b) => a - b);
  const med = sorted[Math.floor(sorted.length / 2)];
  $("replyTime").innerHTML = `Reply <b class="tnum">${(ms / 1000).toFixed(2)} s</b>, median <span class="tnum">${(med / 1000).toFixed(2)} s</span> over ${S.latencies.length} turn${S.latencies.length === 1 ? "" : "s"}`;
}
function markReply(li, ms) {
  li.querySelector(".meta").innerHTML = `replied in <b class="tnum">${(ms / 1000).toFixed(2)} s</b>`;
}

// ---------------------------------------------------------------- facts
function resetFacts() {
  FACT_KEYS.forEach((k) => {
    S.facts[k] = { first: null, firstQuote: null, firstSaid: null, now: "grey", quote: null, said: null, again: 0, count: 0 };
    renderFact(k);
  });
}
function saidText(k, quote, said) {
  if (!quote) return "";
  return `"<span class="q">${escapeHtml(quote)}</span>"${said !== null && said !== undefined && k !== "frequency" ? ` = ${fmt(said)}` : ""}`;
}
// "First" keeps her first answer (the first verdict code gave, as the record counts it) beside "Now".
function renderFact(k) {
  const f = S.facts[k];
  const li = document.querySelector(`.fact[data-fact="${k}"]`);
  li.className = `fact ${f.now}`;
  const showFirst = f.first && f.count > 1;
  li.querySelector(".f-first").innerHTML = showFirst
    ? `First: ${f.firstQuote ? saidText(k, f.firstQuote, f.firstSaid) + ", " : ""}<span class="v-${f.first}">${FIRST_TEXT[f.first]}</span>`
    : "";
  li.querySelector(".f-now").innerHTML = `${showFirst ? "Now: " : ""}${f.quote ? saidText(k, f.quote, f.said) + ". " : ""}<b>${STATUS_TEXT[f.now] || f.now}</b>${f.again ? `, explained again ${f.again}x` : ""}`;
}
function onFact(ev) {
  const f = S.facts[ev.fact];
  if (!f) return;
  f.count++;
  if (!f.first && ["green", "amber", "red", "grey"].includes(ev.status)) {
    f.first = ev.status;
    f.firstQuote = ev.quote;
    f.firstSaid = ev.said;
  }
  Object.assign(f, { now: ev.status, quote: ev.quote, said: ev.said, again: ev.round || 0 });
  // With the number effect the row updates when her figure lands on it; otherwise at once.
  // Her figure assembles at the rhythm of her own answer when its loudness is known (voice, replay).
  const energy = window.samjhoNotes?.lastHerEnvelope() || null;
  const quiet = S.bulk;
  const arrive = () => {
    renderFact(ev.fact);
    if (!quiet) announceFact(ev.fact);
  };
  if (window.samjhoFx) window.samjhoFx.fact(ev, { animate: !S.bulk, onArrive: arrive, energy });
  else arrive();
}
// One short line per checked fact for screen readers (the rows themselves are not a live region).
function announceFact(k) {
  const f = S.facts[k];
  const box = $("factLive");
  const line = document.createElement("p");
  line.textContent = `${FACT_NAMES[k]}: ${STATUS_TEXT[f.now] || f.now}${f.again ? `, explained again ${f.again} times` : ""}.`;
  box.appendChild(line);
  while (box.childElementCount > 5) box.firstElementChild.remove();
}

// ---------------------------------------------------------------- the sealed record
// Five small marks, one per fact, in the colour of that verdict.
function marks(statuses, label) {
  const dots = FACT_KEYS.map((k) => `<i class="mk v-${statuses[k] || "none"}" title="${FACT_NAMES[k]}"></i>`).join("");
  return `<span class="marks" role="img" aria-label="${escapeHtml(label)}">${dots}</span>`;
}

// What the record's consent means, in words. Only "given" is a seal of her agreement.
function consentState(record) {
  if (record.consent === "given") return "given";
  if (record.consent === "declined") return "declined";
  if (record.consent === "not_started") return "not_started";
  if (record.consent === "stopped") return "stopped";
  // Fail-closed outcomes: never a seal of agreement.
  if (["deferred", "not_given", "later", "incomplete"].includes(record.consent)) return record.consent;
  return "open";
}

function renderRecord(record) {
  const box = $("record");
  const state = consentState(record);
  const hold = record.extra_money_reported === true;
  const callback = S.cases.find((c) => c.case === "CALLBACK");
  const afford = S.cases.find((c) => c.case === "AFFORDABILITY_REVIEW");
  const badges =
    (hold ? '<span class="case-badge hold">HOLD_REVIEW</span>' : "") +
    (afford ? '<span class="case-badge hold">AFFORDABILITY_REVIEW</span>' : "") +
    (callback ? '<span class="case-badge callback">CALLBACK</span>' : "") +
    (!hold && !callback && !afford ? '<span class="case-badge" title="No report of extra money, no affordability worry and no callback was needed">NO CASE OPENED</span>' : "");
  const caseNotes =
    (hold ? '<p class="rec-case hold">Held for the grievance officer: she reported a demand for extra money.</p>' : "") +
    (afford ? `<p class="rec-case hold">Affordability review: ${escapeHtml(afford.detail || "she said paying may be hard")}</p>` : "") +
    (callback ? `<p class="rec-case callback">Callback booked: ${escapeHtml(callback.detail || "the lender will call her")}</p>` : "");
  const firsts = record.first_answer || {};
  const facts = FACT_KEYS.map((k) => {
    const f = (record.facts || {})[k];
    const firstKey = firsts[k] || "not asked";
    const first = FIRST_TEXT[firstKey] || firstKey;
    if (!f) return `<li class="v-grey"><b>${FACT_NAMES[k]}</b><span>Not checked. First answer: ${first}.</span></li>`;
    const how = f.explained_again
      ? `Explained again ${f.explained_again}x; first answer: ${first}.`
      : firstKey === "green"
        ? "Right on her first answer."
        : `First answer: ${first}.`;
    const said = f.her_words ? ` She said <span class="q" lang="hi">"${escapeHtml(f.her_words)}"</span>.` : "";
    return `<li class="v-${f.status}"><b>${FACT_NAMES[k]}</b><span><em>${STATUS_TEXT[f.status] || f.status}.</em>${said} ${how}</span></li>`;
  }).join("");
  const nowStatus = Object.fromEntries(FACT_KEYS.map((k) => [k, ((record.facts || {})[k] || {}).status || "none"]));
  const firstStatus = Object.fromEntries(FACT_KEYS.map((k) => [k, firsts[k] && firsts[k] !== "not asked" ? firsts[k] : "none"]));
  const first = record.right_first_answer ?? 0;
  const after = record.right_after_samjho ?? 0;
  const questions = (record.questions_for_lender || []).length;
  const hash = record.seal_sha256 || "";
  // Her own words at the final question, from the sealed log.
  const said = ((record.entries || []).filter((e) => e.kind === "consent").pop() || {}).words || "";
  const title = { given: "Sealed record", declined: "Record: she did not agree", not_started: "Record: not started", stopped: "Record: she asked to stop", deferred: "Record: she wants time", not_given: "Record: not sealed", later: "Record: call her later", incomplete: "Record: the call dropped", open: "Session record" }[state];
  const lead = {
    given: `<p class="rec-consent">Her consent, in her own words: <span class="q" lang="hi">"${escapeHtml(said)}"</span></p>`,
    declined: `<p class="rec-consent calm">She did not agree to the loan on these terms${said ? `, in her words <span class="q" lang="hi">"${escapeHtml(said)}"</span>` : ""}. Nothing was signed; the lender will talk to her.</p>`,
    not_started: '<p class="rec-consent calm">She chose not to start. Nothing was explained and nothing was agreed.</p>',
    stopped: '<p class="rec-consent calm">She asked to stop before agreeing. Nothing was agreed; a person from the lender will call her and answer her questions.</p>',
    deferred: `<p class="rec-consent calm">She wants time, or said paying would be hard${said ? `: <span class="q" lang="hi">"${escapeHtml(said)}"</span>` : ""}. Nothing was sealed; a person from the lender will talk to her.</p>`,
    not_given: `<p class="rec-consent calm">Her yes was not free or clear enough to seal${said ? ` (<span class="q" lang="hi">"${escapeHtml(said)}"</span>)` : ""}. Nothing was sealed; a person from the lender will talk to her.</p>`,
    later: '<p class="rec-consent calm">She asked to be called at another time. Nothing was explained and nothing was agreed.</p>',
    incomplete: '<p class="rec-consent calm">The call ended before the end. What was said so far is sealed; nothing was agreed, and a person will call her back.</p>',
    open: '<p class="rec-consent calm">The session ended before her final answer. Nothing was agreed.</p>',
  }[state];
  const file = `samjho-record-${record.session_id}.json`;
  const verifyCmd = `python scripts/verify_record.py ${file}`;
  box.className = `record is-${state}`;
  box.innerHTML = `
    <div class="rec-head"><h2 id="recTitle" tabindex="-1">${title}</h2><span class="rec-badges">${badges}</span></div>
    ${caseNotes}
    ${lead}
    ${state === "not_started" ? "" : `<div class="rec-score">
      <p><span title="Each fact counts once: right the first time she said it, in her own explanation or when first asked">Right the first time she said it: <b class="s1${first === 5 ? " ok" : ""}">${first} of 5</b>.</span>${marks(firstStatus, `First answer: ${first} of 5 right`)}</p>
      <p><span>Right after Samjho: <b class="s2${after < 5 ? " short" : ""}">${after} of 5</b>.</span>${marks(nowStatus, `After Samjho: ${after} of 5 right`)}</p>
    </div>
    <ul class="rec-list">${facts}</ul>
    <p class="rec-p">Understood all five: <b>${record.understood_all ? "yes" : "no"}</b>. Extra money reported: <b>${record.extra_money_reported === null || record.extra_money_reported === undefined ? "not asked" : hold ? "yes, held for review" : "no"}</b>.${questions ? ` Questions for the lender: <b>${questions}</b>.` : ""}</p>`}
    <div class="seal-hash"><span>${state === "given" ? "Seal" : "Tamper-evident log"}: SHA-256 of the whole session log</span><code>${(hash.match(/.{1,8}/g) || []).join(" ")}</code></div>
    <div class="rec-actions"><button type="button" class="btn btn-voice" id="download"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4v11M7 10l5 5 5-5M5 20h14"/></svg>Download record (JSON)</button></div>
    <div class="verify"><span>Verify offline:</span> <code id="verifyCmd">${escapeHtml(verifyCmd)}</code> <button type="button" class="copy" id="copyVerify">Copy</button></div>`;
  box.hidden = false;
  $("download").onclick = () => {
    // Exactly the record the server sealed, so scripts/verify_record.py prints VALID for this file.
    const blob = new Blob([JSON.stringify(record, null, 2)], { type: "application/json" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = file;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  };
  $("copyVerify").onclick = async () => {
    const btn = $("copyVerify");
    try {
      await navigator.clipboard.writeText(verifyCmd);
      btn.textContent = "Copied";
    } catch (e) {
      // No clipboard (insecure origin): select the command so it can be copied by hand.
      const r = document.createRange();
      r.selectNodeContents($("verifyCmd"));
      const sel = getSelection();
      sel.removeAllRanges();
      sel.addRange(r);
      btn.textContent = "Selected";
    }
    setTimeout(() => (btn.textContent = "Copy"), 1800);
  };
}

// The card opens at its top once the seal has closed (web/js/livefx.js says when), or at once without animation.
async function revealRecord(record, animate) {
  const box = $("record");
  const run = ++S.revealRun;
  if (animate && window.gsap && !reducedMotion) gsap.set(box, { autoAlpha: 0, y: 24 });
  if (window.samjhoFx) await window.samjhoFx.seal(record, { animate, sealed: consentState(record) === "given" });
  if (run !== S.revealRun || box.hidden) return;
  if (animate && window.gsap && !reducedMotion) gsap.to(box, { autoAlpha: 1, y: 0, duration: 0.9, ease: "expo.out" });
  if (innerWidth >= 1000) {
    const convo = box.closest(".convo");
    const top = box.getBoundingClientRect().top - convo.getBoundingClientRect().top + convo.scrollTop - 8;
    convo.scrollTo({ top: Math.max(0, top), behavior: animate && !reducedMotion ? "smooth" : "auto" });
  } else if (window.samjhoStage?.pageTo) window.samjhoStage.pageTo(box, -76);
  else box.scrollIntoView({ block: "start" });
  if (animate) $("recTitle")?.focus({ preventScroll: true });
}

function resetPanel() {
  $("transcript").innerHTML = "";
  $("events").innerHTML = "";
  $("record").hidden = true;
  $("record").innerHTML = "";
  $("replyTime").textContent = "";
  Object.assign(S, { latencies: [], cases: [], awaitingReply: false, turnNote: null, pendingMs: null });
  S.revealRun++;
  $("record").className = "record";
  if (window.gsap) gsap.killTweensOf($("record"));
  $("record").style.removeProperty("opacity");
  $("record").style.removeProperty("visibility");
  $("record").style.removeProperty("transform");
  setStage(null);
  setPill(mode === "replay" ? "replay" : "live");
  resetFacts();
  window.samjhoFx?.reset();
  window.samjhoNotes?.reset();
  $("factLive").innerHTML = "";
  // Events handled in the same task as a reset (a replay seek re-renders everything at once) are not animated,
  // and the conversation's live region stays quiet while it is rebuilt (no screen reader re-reads every note).
  S.bulk = true;
  $("transcript").setAttribute("aria-live", "off");
  clearTimeout(S.bulkT);
  S.bulkT = setTimeout(() => {
    S.bulk = false;
    $("transcript").setAttribute("aria-live", "polite");
  }, 0);
}

// Browser voice: her note appears while she speaks (web/js/voicenotes.js asks for it), before her words arrive.
window.samjhoMakeHerNote = () => {
  if (document.body.dataset.view !== "live") return null;
  const li = addNote("user", "Listening...", null);
  li.classList.add("pending");
  return li;
};

// Shared by every channel: text, browser voice, phone and replay all emit the same events. t: the event's
// time in a replay (seconds from the start of the recording).
function handleEvent(ev, t) {
  switch (ev.type) {
    case "say": {
      const en = ev.en && ev.en !== ev.text ? ev.en : null;
      const li = addNote("bot", ev.text, en);
      window.samjhoNotes?.say(li, ev.text, t);
      // The reply time belongs to the first line Samjho says after she spoke.
      if (S.awaitingReply) {
        S.awaitingReply = false;
        S.turnNote = li;
        if (S.pendingMs !== null) markReply(li, S.pendingMs);
        S.pendingMs = null;
      }
      break;
    }
    case "heard": {
      // The live note she has been speaking into takes her words; otherwise a new note.
      const live = window.samjhoNotes?.claimHer();
      let li = live;
      if (live) {
        live.classList.remove("pending");
        const p = live.querySelector(".note-text");
        p.textContent = ev.text;
        p.lang = isHindi(ev.text) ? "hi" : "";
      } else li = addNote("user", ev.text, null);
      window.samjhoNotes?.heard(li, ev.text, t);
      S.awaitingReply = true;
      S.turnNote = null;
      S.pendingMs = null;
      break;
    }
    case "fact":
      onFact(ev);
      break;
    case "state":
      setStage(ev.state);
      break;
    case "case": {
      const known = CASES[ev.case];
      if (known) {
        S.cases.push({ case: ev.case, detail: ev.detail });
        note(known.text(ev), "case", known.cls, ev.case);
      } else note(ev.detail || ev.case, "case"); // KEY_NOT_SET, BUSY and other notices
      break;
    }
    case "record":
      window.samjhoNotes?.end();
      renderRecord(ev.record);
      // Hiding the answer box would drop keyboard focus to the page; keep it on the session until the
      // record card takes it (revealRecord).
      if ($("say").contains(document.activeElement)) $("liveTitle").focus({ preventScroll: true });
      $("say").hidden = true;
      // SEALED only when she agreed; a declined or unstarted session simply ended.
      if (mode !== "replay") setPill(consentState(ev.record) === "given" ? "sealed" : "ended");
      if (consentState(ev.record) !== "given") $("stageText").textContent = "Ended";
      if (mode === "text" || mode === "replay") setStatus(mode === "replay" ? "Replay: the session's record." : "Session complete.");
      revealRecord(ev.record, !S.bulk);
      break;
    case "latency":
      setReply(ev.ms);
      if (S.turnNote) markReply(S.turnNote, ev.ms);
      else S.pendingMs = ev.ms;
      break;
  }
}
window.samjhoHandleEvent = handleEvent;

// ---------------------------------------------------------------- views
function showView(view, opts = {}) {
  if (document.body.dataset.view === view && !opts.to) return;
  document.body.dataset.view = view;
  $("live").hidden = view !== "live";
  window.samjhoStage?.onView(view, opts);
  if (view === "live") $("liveTitle").focus({ preventScroll: true });
}

// Every channel starts here: name the mode, clear the status line, show the session.
function begin(m) {
  mode = m;
  document.body.dataset.mode = m; // livefx reads it: typing keeps the page still (the live check, 30 Nov)
  $("liveTitle").textContent = MODE_TITLE[m] || "Session";
  $("phoneForm").hidden = true;
  $("recNote").hidden = true;
  $("voiceEnd").hidden = true;
  setStatus("");
  setPill(m === "replay" ? "replay" : "live");
  $("hint").hidden = !(m === "browser" || m === "text");
  // Only this channel's own card stays in the status area: the call card for a call, the player for a replay.
  document.querySelectorAll("#sessionStatus .call-card").forEach((c) => m !== "phone" && c.remove());
  document.querySelectorAll("#sessionStatus .replay-box").forEach((b) => (b.hidden = m !== "replay"));
  window.samjhoNotes?.begin(m === "browser" ? "voice" : m);
  showView("live");
}

async function post(url, body) {
  const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!res.ok) throw new Error((await res.json()).detail || res.statusText);
  return res.json();
}

async function startText() {
  begin("text");
  resetPanel();
  setStatus("Typing mode: Samjho's replies arrive as text. Type her answer below.");
  const data = await post("/api/text/start", { lang: lang() });
  sessionId = data.session_id;
  data.events.forEach(handleEvent);
  $("say").hidden = false;
  $("sayText").focus({ preventScroll: true });
}

$("say").addEventListener("submit", async (e) => {
  e.preventDefault();
  const text = $("sayText").value.trim();
  if (!text || !sessionId) return;
  $("sayText").value = "";
  try {
    const data = await post("/api/text/say", { session_id: sessionId, text });
    data.events.forEach(handleEvent);
  } catch (err) {
    note(err.message, "case");
  }
});

async function loadStatus() {
  const res = await fetch("/api/status");
  const status = await res.json();
  $("codeBox").hidden = !status.access_required;
  const modeNeeds = { browser: "voice", phone: "phone", text: "text", replay: "replay" };
  document.querySelectorAll(".tile").forEach((tile) => {
    const s = status[modeNeeds[tile.dataset.mode]];
    tile.disabled = !s.ready;
    tile.querySelector(".state").textContent = s.ready ? "" : s.reason;
  });
  // Only an option that is off for want of a key earns this line; Replay off just means no session yet,
  // and its own reason already says so.
  // The replay box shows only where the server saves replays (RECORDING_ENABLED); never on the public link.
  const recBox = $("recordConsent")?.closest("label");
  const canRecord = Boolean(status.record && status.record.ready);
  if (recBox) recBox.style.display = canRecord ? "" : "none"; // a class may set display, so not [hidden]
  if (!canRecord && $("recordConsent")) $("recordConsent").checked = false;
  const keyOff = ["voice", "phone"].some((k) => status[k] && !status[k].ready);
  $("keys").textContent = keyOff ? "Some options need API keys and are off here. Typing always works, with no microphone." : "";
  $("keys").hidden = !keyOff;
}

document.querySelector('.tile[data-mode="text"]').addEventListener("click", () => startText().catch((e) => note(e.message, "case")));

// Browser voice (web/voice.js): the same events arrive over a WebSocket and go through handleEvent.
function startBrowserVoice() {
  begin("browser");
  resetPanel();
  sessionId = null;
  $("say").hidden = true;
  return window.samjhoVoice.start(lang());
}
document.querySelector('.tile[data-mode="browser"]').addEventListener("click", () => startBrowserVoice().catch((e) => note(e.message, "case")));

// Real phone call (web/phone.js) and replays (web/replay.js) reset the panel through this.
window.samjhoLang = lang;
window.samjhoReset = () => {
  resetPanel();
  sessionId = null;
  $("say").hidden = true;
};
document.querySelector('.tile[data-mode="phone"]').addEventListener("click", () => window.samjhoPhone.open());
// Once the call is placed, the session view follows it.
window.samjhoShowSession = (m) => begin(m);

// Leaving the session (New session, or the Samjho mark) ends a browser voice session and stops a replay,
// so the mic is never left open behind the landing. A phone call carries on; its phone hangs up on its own.
// Everything a session started is stopped here: the mic and its socket, a replay and its audio, the call's
// watch socket, the voice-notes and number-effect loops, the seal's breathing glow, pending timers.
function leaveSession(to) {
  if (document.body.dataset.view === "live") {
    if (window.samjhoVoice?.active()) window.samjhoVoice.stop("Session ended.");
    window.samjhoReplay?.stop();
    window.samjhoPhone?.stop();
    window.samjhoNotes?.stop();
    resetPanel(); // also resets the print (rings, seal) and the number effect
    $("say").hidden = true;
    sessionId = null;
    mode = null;
  }
  showView("landing", { to });
}
$("newSession").addEventListener("click", () => leaveSession("start"));
document.querySelectorAll('[data-go="landing"]').forEach((a) =>
  a.addEventListener("click", (e) => {
    e.preventDefault();
    leaveSession("top");
  }),
);

// Replay of a recorded consented session (web/replay.js): its events go through handleEvent in time with its audio.
document.querySelector('.tile[data-mode="replay"]').addEventListener("click", () => {
  begin("replay");
  setStatus("Playing a recorded session. Pause or seek with the player; the panel follows.");
  window.samjhoReplay.open().catch((e) => note(e.message, "case"));
});

resetFacts();
loadStatus().catch(() => {
  $("keys").hidden = false;
  $("keys").textContent = "Could not reach the server.";
});
