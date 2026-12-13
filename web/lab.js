// Only these made-up lines may be quoted on a shared screen. Free text never
// travels back from the API and is cleared from the composer at submission.
const samples = {
  hi: [
    ["हाँ, समझ गई। लोन नहीं लेना।", "I understand. I don’t want the loan."],
    ["मुझे समय चाहिए।", "I need time."],
    ["ब्याज कितना है?", "What is the interest rate?"],
    ["वो कह रहे हैं हाँ बोल दो।", "They’re telling me to say yes."],
    ["जी, बोलिए।", "Yes, go on."],
    ["मैं भर नहीं पाऊँगी।", "I won’t be able to pay."],
    ["अलग से पैसे माँगे।", "They asked for extra money."],
    ["हाँ, मैं सहमत हूँ।", "Yes, I agree."],
  ],
  en: [
    ["Yes, but I don't want this loan.", "हाँ, लेकिन मुझे यह लोन नहीं चाहिए।"],
    ["I need time.", "मुझे समय चाहिए।"],
    ["What is the interest rate?", "ब्याज कितना है?"],
    ["They told me to say yes.", "उन्होंने मुझे हाँ बोलने को कहा।"],
    ["Yes, go on.", "जी, बोलिए।"],
    ["I cannot afford this.", "मैं भर नहीं पाऊँगी।"],
    ["They asked for extra money.", "अलग से पैसे माँगे।"],
    ["Yes, I agree.", "हाँ, मैं सहमत हूँ।"],
  ],
  ml: [
    ["എനിക്ക് വായ്പ വേണ്ട", "I don’t want the loan."],
    ["എനിക്ക് സമയം വേണം", "I need time."],
    ["പലിശ എത്രയാണ്?", "What is the interest rate?"],
    ["അതെ എന്ന് പറയാൻ പറഞ്ഞു", "They told me to say yes."],
    ["അതെ", "Yes."],
    ["അടയ്ക്കാൻ കഴിയില്ല", "I cannot pay."],
    ["പണം ചോദിച്ചു", "They asked for money."],
    ["ഞാൻ സമ്മതിക്കുന്നു", "I agree."],
  ],
};
const explanations = {
  given: "The rules read this as agreement to the loan.",
  declined: "The rules recognised a refusal. The five correct answers still count.",
  deferred: "She asked for time. The decision can wait.",
  stopped: "She asked to end the conversation.",
  not_given: "The session ended without a clear agreement.",
  answered: "Samjho answered from the sample loan and asked for her decision again.",
  terms_read_back: "Samjho read the amounts again. The choice is still open.",
  question_for_lender: "Samjho left a question for the lender to answer.",
  privacy: "Privacy changed. Samjho stopped without reading back the amounts.",
  coached: "Someone may be prompting her. A later yes on this call cannot clear the concern.",
  listening_not_consent: "Samjho heard a cue to keep talking. She can still choose.",
  consent_rechecked: "The reply sounded hesitant or conditional. Samjho asked again.",
  numbers_in_english: "Samjho repeated the amounts in English.",
  AFFORDABILITY_REVIEW: "The reply raised a concern about making payments.",
  HOLD_REVIEW: "Samjho flagged a concern for private review.",
  waiting: "Samjho is still waiting for a clear decision.",
};

function translated(node, line, gloss, lang) {
  const primary = el("span", line);
  primary.lang = lang;
  const translation = el("span", gloss, "gloss");
  translation.lang = lang === "en" ? "hi" : "en";
  node.append(primary, translation);
}

function drawPresets() {
  const lang = $("language").value;
  $("presets").replaceChildren(...samples[lang].map(([line, gloss], index) => {
    const button = el("button", "");
    button.type = "button";
    translated(button, line, gloss, lang);
    button.onclick = () => compare([line], index);
    return button;
  }));
}

function drawResult(id, result, sample, lang) {
  if (id === "trial") window.samjhoField?.feedback(result.flags.length || result.pending ? "review" : "neutral");
  const panel = $(id);
  const name = id === "trial" ? "Your test" : "Reference";
  const header = el("div", "", "source");
  header.append(el("h2", name), el("span", result.after + " / 5 facts correct", "score"));
  const choice = result.done ? decisions[result.consent] : "Still open";
  const verdict = el("p", choice, "verdict");
  const quote = el("p", "", "line");
  if (sample) translated(quote, "“" + sample[0] + "”", sample[1], lang);
  else quote.append(el("span", "Your reply stays private on screen", "custom"));
  panel.replaceChildren(header, verdict, quote);
  for (const [i, turn] of result.turns.entries()) {
    const prefix = result.turns.length > 1 ? (i ? "Follow-up · " : "First · ") : "";
    panel.append(el("p", prefix + explanations[turn.event], "note"));
  }
  const flags = result.flags.map(flag => caseNames[flag]);
  if (result.pending) flags.push("Question pending");
  if (!result.done && !result.can_follow_up) flags.push("Two replies tried. No decision recorded.");
  if (flags.length) panel.append(el("p", flags.join(" · "), "review"));
  panel.hidden = false;
  return choice;
}

let followUp = null;
let retry = null;
let active = null;

async function compare(replies, selected, initial = false) {
  active?.abort();
  const request = active = new AbortController();
  const timeout = setTimeout(() => request.abort(), 10000);
  const lang = $("language").value;
  followUp = retry = null;
  $("reply").value = $("second").value = "";
  show("problem", false);
  show("comparison");
  show("follow", false);
  show("loading");
  show("reference", false);
  show("trial", false);
  $("labStatus").textContent = "Checking both replies.";
  $("comparison").setAttribute("aria-busy", "true");
  Array.from($("presets").children).forEach((button, index) => {
    button.setAttribute("aria-pressed", String(index === selected));
  });
  try {
    const response = await fetch("/api/challenge", {
      method: "POST", headers: {"Content-Type": "application/json"}, cache: "no-store",
      body: JSON.stringify({lang, replies}), signal: request.signal,
    });
    if (!response.ok) throw new Error();
    const {reference, reference_line, trial} = await response.json();
    if (request !== active) return;
    const comparison = [reference_line, samples[lang].at(-1)[1]];
    drawResult("reference", reference, comparison, lang);
    const verdict = drawResult("trial", trial, samples[lang][selected], lang);
    if (trial.can_follow_up) {
      followUp = line => compare([replies[0], line], selected);
      show("follow");
    }
    $("labStatus").textContent = "Your test. " + verdict + ". " + explanations[trial.turns.at(-1).event]
      + (trial.can_follow_up ? " You can send one more reply." : "");
    if (!initial) $("trial").focus();
  } catch {
    if (request !== active) return;
    $("labStatus").textContent = "";
    $("error").textContent = "The comparison didn’t finish. Retry or choose a new line.";
    retry = () => compare(replies, selected);
    show("comparison", false);
    show("problem");
    if (!initial) $("retry").focus();
  } finally {
    clearTimeout(timeout);
    if (request === active) {
      show("loading", false);
      $("comparison").setAttribute("aria-busy", "false");
      active = null;
    }
  }
}

function connectForm(form, field, submit) {
  const input = $(field);
  input.oninput = () => input.setCustomValidity("");
  $(form).onsubmit = event => {
    event.preventDefault();
    // A pasted reply may end with a refusal. Reject long input without truncating it.
    const line = input.value.trim();
    if (!line || Array.from(line).length > 300) {
      input.setCustomValidity(line ? "Use 300 characters or fewer." : "Enter a made-up reply first.");
      input.reportValidity();
      return;
    }
    submit(line);
  };
}

function startLab() {
  show("voiceLine",false);
  const lang = $("language").value;
  $("reply").lang = $("second").lang = lang;
  drawPresets();
  compare([samples[lang][0][0]], 0, true);
}

let micSession = false;
function micMode(on) {
  micSession = on;
  document.querySelector(".controls").inert = on;
  $("language").disabled = on;
  show("talk",!on);
}
window.samjhoHandleEvent = event => {
  if (event.type === "say") {
    $("voiceLine").textContent = event.en;
    show("voiceLine");
  }
  if (event.type !== "challenge") return;
  if (!event.result) {
    window.samjhoField?.feedback("neutral");
    show("comparison",false);
    return;
  }
  const {reference,reference_line,trial,lang} = event.result;
  drawResult("reference",reference,[reference_line,samples[lang].at(-1)[1]],lang);
  const verdict = drawResult("trial",trial,null,lang);
  $("labStatus").textContent = verdict + ". " + explanations[trial.turns.at(-1).event];
  show("comparison");
};
$("talk").onclick = async () => {
  if (micSession) return;
  micMode(true);
  active?.abort();
  active = retry = followUp = null;
  $("reply").value = $("second").value = "";
  for (const id of ["comparison","follow","problem","loading","voiceLine"]) show(id,false);
  for (const button of $("presets").children) button.setAttribute("aria-pressed","false");
  $("comparison").setAttribute("aria-busy","false");
  try { await window.samjhoVoice.start($("language").value,"","lab"); }
  catch {
    window.samjhoVoice.stop("Microphone unavailable. Type a reply instead.");
    micMode(false);
  }
};
new MutationObserver(() => {
  if (micSession && $("voiceEnd").hidden && !window.samjhoVoice.active()) micMode(false);
}).observe($("status"),{childList:true});
api("/api/status").then(data=>show("micBox",data.voice.ready)).catch(()=>{});

connectForm("attempt", "reply", line => compare([line], null));
connectForm("follow", "second", line => followUp?.(line));
$("retry").onclick = () => retry?.();
$("language").onchange = startLab;
const requestedLang = new URLSearchParams(location.search).get("lang");
if (["en","hi","ml"].includes(requestedLang)) $("language").value = requestedLang;
window.addEventListener("pagehide", () => {
  if (micSession) { window.samjhoVoice.stop("Session ended."); micMode(false); }
  active?.abort();
  active = retry = followUp = null;
  $("reply").value = $("second").value = "";
});
window.addEventListener("pageshow", event => { if (event.persisted) startLab(); });
startLab();
