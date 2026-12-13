"use strict";

// The original start link still goes straight to the classic session picker.
if (location.hash === "#start") location.replace("/classic#start");

const $ = id => document.getElementById(id);
const lang = () => $("language").value;
const amount = n => "₹" + n.toLocaleString("en-IN");
const clip = $("clip");
const chapters = [...$("chapters").querySelectorAll("button")];
const titles = ["", "Cash in hand", "The fifth week", "Two endings"];
let active, loan, current = 0, turn, slow = false;

function element(tag, text, className = "") {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = className;
  return node;
}

function button(label, run, className = "") {
  const node = element("button", label, className);
  node.onclick = run;
  return node;
}

function link(label, path) {
  const a = element("a", label);
  a.href = path;
  return a;
}

function heading(plain, accent) {
  $("headline").replaceChildren(plain, element("em", accent));
}

function notice(message) {
  $("error").textContent = message;
  $("error").hidden = !message;
}

async function request(path, signal, body) {
  const options = {cache:"no-store", signal};
  if (body) Object.assign(options, {
    method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body),
  });
  const response = await fetch(path, options);
  if (!response.ok) throw new Error("Example unavailable");
  return response.json();
}

function syncPlayer() {
  const paused = clip.paused || clip.ended;
  $("pause").setAttribute("aria-label", paused ? "Play explanation" : "Pause explanation");
  $("pause").querySelector("use").setAttribute("href", paused ? "#triangle" : "#bars");
  const duration = Number.isFinite(clip.duration) ? clip.duration : 0;
  const seconds = Math.floor(clip.currentTime);
  const clock = t => Math.floor(t / 60) + ":" + String(Math.floor(t % 60)).padStart(2, "0");
  $("time").textContent = clock(seconds) + " / " + clock(duration);
  $("seek").value = duration ? 100 * clip.currentTime / duration : 0;
  $("seek").setAttribute("aria-valuetext", $("time").textContent);
  $("seek").disabled = !duration;
  $("track").style.setProperty("--progress", $("seek").value + "%");
}

for (const event of ["timeupdate","loadedmetadata","pause","playing","ended"]) {
  clip.addEventListener(event, syncPlayer);
}

$("seek").oninput = () => {
  if (Number.isFinite(clip.duration)) clip.currentTime = clip.duration * Number($("seek").value) / 100;
};
$("slow").onclick = () => {
  slow = !slow;
  $("slow").textContent = slow ? "0.8×" : "1×";
  $("slow").setAttribute("aria-label", "Slower playback, " + $("slow").textContent);
  $("slow").setAttribute("aria-pressed", String(slow));
  clip.playbackRate = slow ? .8 : 1;
};
$("pause").onclick = () => clip.paused ? listen(active) : clip.pause();

function stop() {
  active?.abort();
  clip.pause();
  clip.removeAttribute("src");
  clip.load();
  $("track").classList.remove("drawn");
  $("caption").textContent = $("audioNotice").textContent = "";
  $("narrator").hidden = true;
  notice("");
}

async function listen(owner) {
  $("audioNotice").textContent = "";
  try {
    clip.playbackRate = slow ? .8 : 1;
    await clip.play();
  } catch (err) {
    if (owner !== active || err.name === "AbortError") return;
    $("audioNotice").textContent = err.name === "NotAllowedError"
      ? "Tap play to hear this line." : "Audio unavailable. Read the caption or try play again.";
  }
}

// Derive the seek bar from this exact sample. Keep a normal slider if decoding is unavailable.
async function waveform(url, owner) {
  try {
    const response = await fetch(url, {signal:owner.signal});
    if (!response.ok) return;
    const decoder = new OfflineAudioContext(1, 1, 16000);
    const decoded = await decoder.decodeAudioData(await response.arrayBuffer());
    if (active !== owner) return;
    const samples = decoded.getChannelData(0);
    const peaks = Array.from({length:96}, (_,i) => {
      let peak = 0;
      for (let j = Math.floor(i * samples.length / 96); j < (i+1) * samples.length / 96; j++) {
        peak = Math.max(peak, Math.abs(samples[j]));
      }
      return peak;
    });
    const max = Math.max(.001, ...peaks);
    const path = peaks.map((peak,i) => {
      const height = 1 + 16 * Math.sqrt(peak / max);
      return "M" + (i * 4 + 2) + " " + (20 - height) + "v" + (2 * height);
    }).join("");
    $("wave").setAttribute("d", path);
    $("track").classList.add("drawn");
  } catch { /* The native time control remains available. */ }
}

function narrate(result) {
  $("narrator").hidden = false;
  $("caption").lang = lang();
  $("caption").textContent = result.events.at(-1).text;
  $("pause").parentElement.hidden = !result.audio;
  if (!result.audio) {
    $("audioNotice").textContent = "No matching audio. Read the caption or continue.";
    return;
  }
  clip.src = result.audio;
  syncPlayer();
  listen(active);
  waveform(result.audio, active);
}

function cash() {
  heading("A loan of ", amount(loan.sanctioned) + ".");
  $("copy").append("How much reaches her hand?");
  const list = element("div", "", "ledger");
  for (const [name,figure] of [["Processing",loan.fee],["Insurance",loan.insurance],["In her hand",loan.cash_in_hand]]) {
    const item = element("span", name);
    item.append(element("b", amount(figure)));
    list.append(item);
  }
  $("copy").append(list);
  $("actions").append(button("Count the payments →", () => openScene(2), "primary"), link("Compare loans",$("guide").href));
}

function month({stage, due, previous, balance, budget, result}) {
  const gap = balance < 0 ? " short" : " left";
  if (stage === "done") {
    heading(amount(Math.abs(balance)), gap + ".");
    const total = previous * loan.instalment;
    $("copy").append((result === "matched" ? "You spotted it. " : "") +
      "A fifth due date takes the month from " + amount(total - loan.instalment) + " to " +
      amount(total) + ". Her budget is still " + amount(budget) + ".");
    $("actions").append(button("Compare endings →", () => openScene(3), "primary"),
      link("See the calendar",$("guide").href + "#calendar"));
    return;
  }
  if (previous) {
    heading("And with ", "five?");
    $("copy").append((result === "matched" ? "Right. " : "") + "Four payments leave " + amount(balance) +
      ". Will " + amount(budget) + " still cover five?");
  } else {
    heading("Will ", amount(budget) + " do?");
    $("copy").append("After essentials, she has " + amount(budget) + ". Can she cover four weekly payments?");
  }
  const weeks = element("div", "", "weeks");
  for (let i=0; i<due; i++) {
    const tile = element("span", amount(loan.instalment));
    tile.style.setProperty("--i", i);
    weeks.append(tile);
  }
  $("copy").append(weeks);
  for (const [label, question] of [["Enough","enough"],["Short","short"],["Show me","show me"]]) {
    $("actions").append(button(label, () => openScene(2, {question, month_stage:stage}), "secondary"));
  }
}

function verify(receipt) {
  const text = JSON.stringify(receipt);
  try {
    sessionStorage.setItem("samjho_story_receipt", text);
    if (sessionStorage.getItem("samjho_story_receipt") === text) {
      location.assign("/proof#story");
      return;
    }
  } catch { /* Offer the same signed file if tab storage is unavailable. */ }
  const a = link("", URL.createObjectURL(new Blob([text], {type:"application/json"})));
  a.download = "samjho-story.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  notice("Tab storage is blocked. Open the downloaded sample using Verify receipt.");
}

function ending(result, name) {
  const verdicts = {given:"Agreed",declined:"Declined",deferred:"Later",not_given:"No agreement"};
  const hold = result.flags.includes("HOLD_REVIEW");
  const slip = element("div", "", "ending");
  const separator = lang() === "ml" ? " " : "” “";
  const quote = element("p", "“" + (result.lead ? result.lead + separator : "") + result.line + "”");
  quote.lang = lang();
  slip.append(element("small", name + " · " + result.after + "/5 facts"),
    element("div", hold ? "Private review" : verdicts[result.consent], "verdict"), quote);
  if (result.receipt) {
    const check = button("Verify receipt ↗", () => verify(result.receipt));
    check.setAttribute("aria-label", "Verify receipt for " + name);
    slip.append(check);
  } else slip.append(element("span", "Receipt unavailable", "fine"));
  return slip;
}

function compare([base, other], selected) {
  const demand = selected === "pressure";
  heading(demand ? "Same yes. " : "Same facts. ", "Different ending.");
  const summary = demand ? "In the replay she reports a demand for extra money. Her yes cannot clear the concern. A person needs to review it privately."
    : selected === "decline" ? "She can understand every term and still refuse the loan."
    : "She wants time. Her decision can wait.";
  const pair = element("div", "", "versus");
  pair.append(ending(base,"Original"), ending(other,"Replay"));
  $("copy").append(summary, pair);
  for (const [id,name] of [["pressure","Extra demand"],["decline","Refusal"],["later","More time"]]) {
    const choice = button(name, () => openScene(3, {ending:id}), "preset");
    choice.setAttribute("aria-pressed", String(selected === id));
    $("actions").append(choice);
  }
  $("actions").append(link("Try your own reply →","/lab?lang=" + lang()));
}

function cover() {
  stop();
  active = null;
  current = 0;
  document.body.classList.remove("inside");
  $("cover").hidden = false;
  $("scene").hidden = true;
  $("cover").querySelector(".row").append($("languageControl"));
  sceneArt(0);
  $("playStory").focus({preventScroll:true});
  window.scrollTo(0,0);
}

function sceneArt(number) {
  for (const [i, node] of chapters.entries()) {
    if (i + 1 === number) node.setAttribute("aria-current","step");
    else node.removeAttribute("aria-current");
  }
  for (const img of $("art").querySelectorAll("img")) {
    img.classList.toggle("visible", img.dataset.still === ["call","cash","rain","call"][number]);
  }
}

async function openScene(number, options = {}) {
  const preserveLanguage = document.activeElement === $("language");
  stop();
  current = number;
  turn = options;
  const owner = active = new AbortController();
  const timeout = setTimeout(() => owner.abort(), 8000);
  const language = lang();
  document.body.classList.add("inside");
  $("cover").hidden = true;
  $("scene").hidden = false;
  $("chapter").textContent = "0" + number + " / " + titles[number];
  if (!$("languages").children.length) $("languages").append($("languageControl"));
  $("loading").hidden = false;
  $("frame").setAttribute("aria-busy","true");
  $("frame").classList.remove("entered");
  $("headline").replaceChildren();
  $("copy").replaceChildren();
  $("actions").replaceChildren();
  $("frame").hidden = true;
  $("note").textContent = number === 3 ? "Synthetic sessions · Text only · No loan is issued"
    : "Synthetic voice · Mic off · " + (number === 2 ? "Choose a button to answer" : "Sample loan A");
  sceneArt(number);
  try {
    if (number === 3) {
      const selected = options.ending || "pressure";
      const replies = await Promise.all(["agree", selected].map(ending =>
        request("/api/challenge/story", owner.signal, {lang:language, ending})));
      if (active !== owner) return;
      compare(replies, selected);
    } else {
      if (!loan) {
        const data = await request("/api/guide",owner.signal);
        if (active !== owner) return;
        loan = data.examples.find(item => item.id === "SAMPLE-JLG-50000");
      }
      const result = await request("/api/guide",owner.signal,{
        lang:language,loan:loan.id,question:number === 1 ? "cash" : "test me",...options,
      });
      if (active !== owner) return;
      if (number === 1) cash();
      else month(result.events[0].month);
      narrate(result);
    }
  } catch {
    if (active !== owner) return;
    owner.abort();
    heading("Scene ", "unavailable.");
    $("copy").textContent = "Check the connection to Samjho or open another chapter.";
    $("actions").replaceChildren(button("Try again", () => openScene(number, options), "primary"));
    $("note").textContent = "";
  } finally {
    clearTimeout(timeout);
    if (active === owner) {
      $("frame").setAttribute("aria-busy","false");
      $("frame").hidden = false;
      $("loading").hidden = true;
      $("frame").classList.add("entered");
      if (!preserveLanguage) $("headline").focus({preventScroll:true});
      window.scrollTo(0,0);
    }
  }
}

$("back").onclick = cover;
$("playStory").onclick = () => openScene(1);
for (const [i,node] of chapters.entries()) node.onclick = () => openScene(i+1);
function syncLanguage() {
  for (const [id,path] of [["live","stage"],["guide","guide"],["lab","lab"]]) {
    $(id).href = "/" + path + "?lang=" + lang();
  }
}
syncLanguage();
window.addEventListener("pageshow", syncLanguage);
$("language").onchange = () => {
  syncLanguage();
  if (current) openScene(current, turn);
};
function menu(expanded) {
  $("menu").setAttribute("aria-expanded", String(expanded));
  $("nav").classList.toggle("open", expanded);
  if (expanded) $("guide").focus();
}
$("menu").onclick = () => menu(!$("nav").classList.contains("open"));
document.addEventListener("focusin",event => {
  if (!event.target.closest("#menu, #nav")) menu(false);
});
document.addEventListener("click",event => {
  if (!event.target.closest("#menu, #nav")) menu(false);
});
document.addEventListener("keydown",event => {
  if (event.key === "Escape" && $("nav").classList.contains("open")) {
    menu(false);
    $("menu").focus();
  }
});
$("screen").hidden = !document.fullscreenEnabled;
$("screen").onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else await document.documentElement.requestFullscreen();
  } catch { notice("Full screen is unavailable in this browser."); }
};
document.addEventListener("fullscreenchange", () => {
  const full = Boolean(document.fullscreenElement);
  $("screen").title = full ? "Exit full screen" : "Full screen";
  $("screen").setAttribute("aria-label", $("screen").title);
  $("screen").querySelector("use").setAttribute("href", full ? "#shrink" : "#expand");
});
window.addEventListener("pagehide", () => clip.pause());
