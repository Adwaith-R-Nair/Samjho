"use strict";

const columns = [
  ["sanctioned","Loan amount","cash"],["fee","Processing fee","cash"],["insurance","Insurance","cash"],
  ["cash_in_hand","Cash received","cash"],["instalment","Every week","weekly"],
  ["instalments","Number of weeks","weekly"],["total","Total repayment","total"],
  ["difference","Paid above cash","total"],["apr","Stated APR","apr"]
];
const questions = {
  en:["Where does my money go?","How often?","Total cost","Miss a week","Compare both","APR"],
  hi:["कितना कटेगा?","किस्त","कुल रकम","किस्त छूट गई तो?","दोनों","ब्याज"],
  ml:["കൈയിൽ എത്ര കിട്ടും?","ഓരോ ആഴ്ചയും?","ആകെ എത്ര?","തവണ മുടങ്ങിയാൽ?","രണ്ടും","പലിശ"]
};
const exerciseWords = {
  en:["Test me","I have enough","I fall short","Show me"],
  hi:["सवाल पूछो","पूरे","कम","समझाओ"],
  ml:["ചോദ്യം ചോദിക്കൂ","തികയും","തികയില്ല","പറയൂ"]
};
const topics = ["cash","weekly","total","late","compare","apr","month"];
let monthStage = null;
let practiceBudget;
const names = {cash:"Cash in hand",weekly:"Repayment schedule",total:"Cash versus repayment",late:"A missed payment",
  compare:"Compare both",apr:"Annual percentage rate",private:"Keep your details private",summary:"Loan recap",
  safety:"Speak privately",start:"Voice guide",stop:"Practice finished",unknown:"Ask the lender",
  month:"Count the due dates"};
const amount = n => "₹" + n.toLocaleString("en-IN");
const lang = () => $("language").value;
let loans = [], selected = 0, active = "", loading = false, ready = false, speaking = false;
const label = i => (i ? "B" : "A") + " · " + amount(loans[i].sanctioned);
const clip = $("clip");
function silence() {
  clip.pause();
  clip.removeAttribute("src");
  clip.load();
  show("sound",false);
}
$("listen").onclick = async () => {
  if (!clip.paused) return clip.pause();
  try {
    clip.playbackRate = $("speed").getAttribute("aria-pressed") === "true" ? .8 : 1;
    await clip.play();
  } catch (err) {
    if (err.name !== "AbortError") notice("Audio unavailable. The written explanation is still here.");
  }
};
clip.onplaying = () => { $("listen").textContent = "Ⅱ Pause"; };
clip.onpause = () => { $("listen").textContent = clip.ended ? "↻ Hear again" : "▶ Hear it"; };
clip.onended = () => { $("listen").textContent = "↻ Hear again"; };
$("speed").onclick = () => {
  const slower = $("speed").getAttribute("aria-pressed") !== "true";
  $("speed").setAttribute("aria-pressed",String(slower));
  clip.playbackRate = slower ? .8 : 1;
};
window.addEventListener("pagehide", () => { clip.pause(); if (speaking) window.samjhoVoice.stop("Session ended."); });

function sheet() {
  const heading = el("tr","");
  heading.append(el("th","Sample"),el("th","A"),el("th","B"));
  for (const item of heading.children) item.scope = "col";
  $("head").replaceChildren(heading);
  $("sheet").replaceChildren();
  for (const [field,title,group] of columns) {
    const tr = el("tr","");
    tr.dataset.focus = group;
    tr.classList.toggle("key",["cash_in_hand","instalment","total"].includes(field));
    const name = el("th",title);
    name.scope = "row";
    tr.append(name);
    for (const data of loans) {
      const value = data[field];
      tr.append(el("td",field === "apr" ? value + "%" : field === "instalments" ? String(value) :
        (["fee","insurance"].includes(field) ? "−" : "") + amount(value)));
    }
    $("sheet").append(tr);
  }
}

function budget() {
  const value = Number($("available").value);
  $("budget").textContent = amount(value);
  $("available").setAttribute("aria-valuetext",value + " rupees");
  $("balance").replaceChildren(...loans.map((data,i)=>{
    const delta = value-data.instalment;
    const item = el("div","",delta < 0 ? "red" : "valid");
    item.append(el("span",label(i)),el("b",delta === 0 ? "Exact payment" :
      amount(Math.abs(delta)) + (delta < 0 ? " short" : " left")));
    return item;
  }));
}

function lock() {
  const busy = loading || speaking;
  $("ask").inert = busy;
  $("predictions").inert = busy;
  $("loans").inert = busy;
  $("language").disabled = busy;
  $("talk").disabled = busy || !ready;
  $("openDates").disabled = $("showDates").disabled = busy;
  show("talk",!speaking);
  show("begin",!speaking);
  for (const button of $("prompts").children) button.disabled = busy;
}

function highlight(topic) {
  active = topic;
  $("topic").textContent = (names[topic] || "Samjho") + (["apr","compare","start","stop","unknown","private","safety"].includes(topic)
    ? "" : " · Sample " + (selected ? "B" : "A"));
  for (const tr of document.querySelectorAll("table tr")) {
    tr.classList.toggle("focus",tr.dataset.focus === topic || (topic === "late" && tr.dataset.focus === "weekly"));
    Array.from(tr.children).forEach((cell,i) => cell.classList.toggle("selected",i === selected + 1));
  }
  Array.from($("prompts").children).forEach((button,i) => button.setAttribute("aria-pressed",String(topics[i] === topic)));
}

function drawMonth(data) {
  monthStage = data?.due ? data.stage : null;
  practiceBudget = data?.budget;
  show("showDates",calendarReady && !speaking && (data?.stage === "done" || (!data && active === "weekly")));
  show("month", Boolean(data));
  show("predictions", Boolean(monthStage) && !speaking);
  if (!data) return;
  const weekly = loans[selected].instalment;
  const row = (count, balance) => {
    const item = el("div", "", "scheduleLine");
    item.append(el("b", count + " due"));
    const cells = el("span", "", "payments");
    cells.setAttribute("aria-hidden", "true");
    for (let i = 0; i < count; i++) cells.append(el("i", amount(weekly)));
    const delta = balance === undefined ? "?" : amount(Math.abs(balance)) + (balance < 0 ? " short" : " left");
    item.append(cells, el("strong",delta,balance === undefined ? "" : balance < 0 ? "red" : "valid"));
    return item;
  };
  const rows = [];
  if (data.previous) rows.push(row(data.previous, data.balance));
  if (data.due) rows.push(row(data.due));
  else {
    const other = 9 - data.previous;
    rows.unshift(row(other, data.budget - other * weekly));
  }
  $("schedule").replaceChildren(...rows);
  const feedback = {matched:"You got it. ",revisit:"Let’s count together. ",explained:""};
  $("math").textContent = (feedback[data.result] || "") + "Practice budget " + amount(data.budget) +
    (data.previous ? " · " + data.previous + " × " + amount(weekly) + " = " + amount(weekly * data.previous) : "");
}

function receive(ev) {
  if (ev.type === "guide") {
    window.samjhoField?.feedback(ev.month?.result || ev.intent);
    highlight(ev.intent);
    drawMonth(ev.month);
  }
  if (ev.type === "case") notice("Voice unavailable. Type a question or try again.");
  if (ev.type === "say") {
    $("response").lang = lang();
    $("response").textContent = ev.text;
    $("translation").textContent = ev.en;
    show("translation",lang() !== "en");
  }
}
window.samjhoHandleEvent = receive;

async function ask(question) {
  if (!question.trim() || speaking || loading) return;
  if (question.length > 300) return notice("Please use a question of up to 300 characters.");
  const focus = document.activeElement;
  silence();
  loading = true;
  lock();
  notice();
  $("topic").textContent = "Checking the statement...";
  try {
    const result = await api("/api/guide",{loan:loans[selected].id,lang:lang(),question,month_stage:monthStage});
    $("question").value = "";
    result.events.forEach(receive);
    if (result.audio) {
      clip.src = result.audio;
      $("listen").textContent = "▶ Hear it";
      show("sound");
    }
  } catch {
    highlight(active);
    notice("Could not get an answer. Check the connection and try again.");
  } finally {
    loading = false;
    lock();
    if (focus && $("predictions").contains(focus) && $("predictions").hidden) $("question").focus({preventScroll:true});
    else focus?.focus({preventScroll:true});
  }
}

function select(index) {
  if (loading || speaking) return;
  selected = index;
  drawMonth(null);
  Array.from($("loans").children).forEach((button,i)=>button.setAttribute("aria-pressed",String(i === index)));
  document.querySelector("a.invest").href = "/invest?lang=" + lang();
  $("begin").href = "/stage?" + new URLSearchParams({lang:lang(),loan:loans[index].id});
  $("begin").textContent = "Start conversation " + label(index) + " →";
  $("question").lang = lang();
  $("question").value = "";
  $("question").placeholder = questions[lang()][0];
  const option = q => {
    const button = el("button",q);
    button.lang = lang();
    button.onclick = () => ask(q);
    return button;
  };
  const [start, ...responses] = exerciseWords[lang()];
  $("prompts").replaceChildren(...[...questions[lang()],start].map(option));
  $("predictions").replaceChildren(...responses.map(option));
  ask(questions[lang()][0]);
}
$("ask").onsubmit = e => { e.preventDefault(); ask($("question").value); };
$("language").onchange = () => select(selected);
$("available").oninput = budget;
const calendarReady = typeof openCalendar === "function" && typeof $("calendar").showModal === "function";
function viewDates() {
  clip.pause();
  openCalendar(loans[selected],selected ? "B" : "A",practiceBudget);
}
$("openDates").onclick = $("showDates").onclick = viewDates;
$("talk").onclick = async () => {
  if (!ready || speaking || loading) return;
  silence();
  notice();
  speaking = true;
  drawMonth(null);
  lock();
  try { await window.samjhoVoice.start(lang(), loans[selected].id, "guide"); }
  catch {
    window.samjhoVoice.stop("Voice stopped.");
    notice("Check microphone permission or type a question instead.");
    speaking = false;
    lock();
  }
};
new MutationObserver(()=>{
  if (speaking && $("voiceEnd").hidden && !window.samjhoVoice.active()) {
    speaking = false;
    drawMonth(null);
    lock();
  }
}).observe($("status"),{childList:true});

async function openGuide() {
  show("retry",false);
  show("loading");
  notice();
  try {
    const result = await api("/api/guide");
    loans = result.examples;
    sheet();
    budget();
    $("loans").replaceChildren(...loans.map((loan,i)=>{
      const button = el("button",label(i));
      button.onclick = () => select(i);
      return button;
    }));
    show("panes");
    show("openDates",calendarReady);
    select(0);
    if (calendarReady && location.hash === "#calendar") viewDates();
  } catch {
    notice("The sample statements did not load. Try again.");
    show("retry");
  } finally { show("loading",false); }
  ready = await api("/api/status").then(s=>s.voice.ready).catch(()=>false);
  $("status").textContent = ready ? "Choose the mic or a question." : "Mic offline. Use the questions below.";
  lock();
}
$("retry").onclick = openGuide;
const requestedLang = new URLSearchParams(location.search).get("lang");
if (["hi","en","ml"].includes(requestedLang)) $("language").value = requestedLang;
openGuide();
