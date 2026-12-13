"use strict";

// The original start link still goes straight to the classic session picker.
if (location.hash === "#start") location.replace("/classic#start");

const $ = id => document.getElementById(id);
const lang = () => $("language").value;
const amount = n => "₹" + n.toLocaleString("en-IN");
const clip = $("clip");
const chapters = [...$("chapters").querySelectorAll("[data-scene]")];
const titles = [
  ["Cash in hand","हाथ में रकम","കയ്യിൽ കിട്ടുന്നത്"],
  ["The fifth week","पाँचवाँ हफ़्ता","അഞ്ചാം ആഴ്ച"],
  ["Two endings","दो अंत","രണ്ട് അവസാനങ്ങൾ"],
];
const panels = [...document.querySelectorAll(".storyPanel")];
const choose = (en, hi, ml) => ({en, hi, ml})[lang()];
const label = (id, text) => $(id).setAttribute("aria-label", text);
const memories = [];
let active, loan, current = 0, turn, slow = false;

function translate() {
  document.documentElement.lang = lang();
  for (const [selector,en,hi,ml] of [
    ["#guide","Loan guide","लोन गाइड","വായ്പാ സഹായി"],
    ["#invest","SIP lab","एसआईपी अभ्यास","എസ്ഐപി പഠനം"],
    ["#lab","Try a reply","जवाब आज़माएँ","മറുപടി പറയാം"],
    ["#review","Review","समीक्षा","പരിശോധന"],
    ["#proof","Verify receipt","रसीद जाँचें","രസീത് പരിശോധിക്കുക"],
    ["#classic,.compactClassic","Classic view","क्लासिक","ക്ലാസിക്"],
    ["#live span","Conversation","बातचीत","സംസാരം"],
    ["#cover .kicker","An interactive voice story","सुनिए और चुनिए","കേൾക്കാം, തീരുമാനിക്കാം"],
    ["#cover .deck","Before she says yes to a loan, can she explain what it will cost her?",
     "लोन के लिए हाँ कहने से पहले, क्या वह अपने शब्दों में इसकी लागत समझा सकती है?",
     "വായ്പയ്ക്ക് സമ്മതിക്കും മുമ്പ് അതിന്റെ ചെലവ് സ്വന്തം വാക്കുകളിൽ പറയാൻ അവൾക്ക് കഴിയുമോ?"],
    ["#cover .fine","Synthetic loan and voice · No mic needed","काल्पनिक लोन और कृत्रिम आवाज़ · माइक की ज़रूरत नहीं","മാതൃകാ വായ്പയും കൃത്രിമ ശബ്ദവും · മൈക്ക് വേണ്ട"],
    ["#scrollCue span","Scroll to explore","नीचे स्क्रॉल करें","താഴേക്ക് നീക്കുക"],
    ["#loading","Opening the example…","उदाहरण खुल रहा है…","ഉദാഹരണം തുറക്കുന്നു…"],
  ]) document.querySelectorAll(selector).forEach(node => { node.textContent = choose(en,hi,ml); });
  document.querySelector("h1").replaceChildren(choose("Her voice.","उसकी आवाज़।","അവളുടെ ശബ്ദം."), element("br",""),
    element("em",choose("Her choice.","उसका फ़ैसला।","അവളുടെ തീരുമാനം.")));
  $("playStory").lastChild.textContent = choose("Play story","कहानी सुनें","കഥ കേൾക്കാം");
  $("language").querySelector('[value="ml"]').textContent = choose("മലയാളം · Beta","മലയാളം · बीटा","മലയാളം · ബീറ്റ");
  chapters.forEach((node,i) => {
    const title = choose(...titles[i]);
    node.querySelector("span").lastChild.textContent = title;
    const preview = panels[i+1].querySelector(".preview");
    preview.replaceChildren(element("p","0" + (i+1),"kicker"),element("h2",title));
    const open = link(choose("Open chapter","अध्याय खोलें","ഭാഗം തുറക്കുക") + " ↓",node.hash);
    open.onclick = event => {event.preventDefault(); openScene(i+1,{}, "silent");};
    preview.append(open);
  });
  label("language",choose("Story language","कहानी की भाषा","കഥയുടെ ഭാഷ"));
  label("scene",choose("Interactive story","आवाज़ की कहानी","ശബ്ദകഥ"));
  label("chapters",choose("Story chapters","कहानी के अध्याय","കഥയുടെ ഭാഗങ്ങൾ"));
  label("menu",choose("Menu","मेन्यू","മെനു"));
  label("back",choose("Back to title","शुरुआत पर जाएँ","തുടക്കത്തിലേക്ക്"));
  label("seek",choose("Seek in explanation","आवाज़ में आगे या पीछे जाएँ","ശബ്ദം മുന്നോട്ടോ പിന്നോട്ടോ നീക്കുക"));
  document.querySelector(".brand").setAttribute("aria-label",choose("Samjho home","Samjho मुख्य पृष्ठ","Samjho തുടക്കം"));
  syncSpeed();
  syncScreen();
}

function reaction(tone = "", title = "", detail = "", count = 5) {
  document.body.dataset.tone = tone;
  const tag = $("printLabel");
  tag.hidden = !title;
  tag.querySelector("small").textContent = title;
  tag.querySelector("strong").textContent = detail;
  document.dispatchEvent(new CustomEvent("storyprint", {detail:{tone,count,current}}));
}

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
  $("pause").setAttribute("aria-label", paused ? choose("Play explanation","सुनें","കേൾക്കുക") : choose("Pause explanation","रोकें","താൽക്കാലികമായി നിർത്തുക"));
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
  slow = !slow; syncSpeed();
};
function syncSpeed() {
  $("slow").textContent = slow ? "0.8×" : "1×";
  $("slow").setAttribute("aria-label", choose("Slower playback, ","धीमी गति, ","വേഗം കുറയ്ക്കുക, ") + $("slow").textContent);
  $("slow").setAttribute("aria-pressed", String(slow));
  clip.playbackRate = slow ? .8 : 1;
};
$("pause").onclick = () => clip.paused ? listen(active) : clip.pause();

function stop() {
  reaction();
  clip.storyPeaks = null;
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
      ? choose("Tap play to hear this line.","सुनने के लिए प्ले दबाएँ।","കേൾക്കാൻ പ്ലേ അമർത്തുക.") : choose("Audio unavailable. Read the caption or try play again.","आवाज़ उपलब्ध नहीं। नीचे पढ़ें या फिर सुनें।","ശബ്ദം ലഭ്യമല്ല. വായിക്കുക അല്ലെങ്കിൽ വീണ്ടും ശ്രമിക്കുക.");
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
    clip.storyPeaks = peaks.map(peak => peak / max);
    const path = peaks.map((peak,i) => {
      const height = 1 + 16 * Math.sqrt(peak / max);
      return "M" + (i * 4 + 2) + " " + (20 - height) + "v" + (2 * height);
    }).join("");
    $("wave").setAttribute("d", path);
    $("track").classList.add("drawn");
  } catch { /* The native time control remains available. */ }
}

function narrate(result, play) {
  $("narrator").hidden = false;
  $("caption").lang = lang();
  $("caption").textContent = result.events.at(-1).text;
  $("pause").parentElement.hidden = !result.audio;
  if (!result.audio) {
    $("audioNotice").textContent = choose("No matching audio. Read the caption or continue.","आवाज़ उपलब्ध नहीं। नीचे पढ़ें या आगे बढ़ें।","ശബ്ദം ലഭ്യമല്ല. വായിക്കുക അല്ലെങ്കിൽ തുടരുക.");
    return;
  }
  clip.src = result.audio;
  syncPlayer();
  if (play) listen(active);
  waveform(result.audio, active);
}

function cash() {
  heading(choose("A loan of ","लोन की रकम ","വായ്പ "), amount(loan.sanctioned) + ".");
  $("copy").append(choose("How much reaches her hand?","उसके हाथ में कितना आएगा?","കയ്യിൽ എത്ര കിട്ടും?"));
  const list = element("div", "", "ledger");
  const figures = [
    [choose("Processing","प्रोसेसिंग शुल्क","ഫീസ്"), loan.fee],
    [choose("Insurance","बीमा","ഇൻഷുറൻസ്"), loan.insurance],
    [choose("In her hand","हाथ में","കയ്യിൽ"), loan.cash_in_hand],
  ];
  for (const [name,figure] of figures) {
    const item = element("span", name);
    item.append(element("b", amount(figure)));
    list.append(item);
  }
  $("copy").append(list);
  reaction("violet",choose("Cash in hand","हाथ में रकम","കയ്യിൽ കിട്ടുന്നത്"),amount(loan.cash_in_hand));
  $("actions").append(button(choose("Count the payments","किस्तें गिनें","തവണകൾ എണ്ണാം") + " →", () => openScene(2), "primary"),
    link(choose("Compare loans","लोन की तुलना करें","വായ്പകൾ താരതമ്യം ചെയ്യാം"),$("guide").href));
}

function month({stage, due, previous, balance, budget, result}) {
  const gap = balance < 0 ? choose(" short"," कम"," കുറവ്") : choose(" left"," बाकी"," ബാക്കി");
  const tone = {matched:"green", revisit:"red", explained:"amber"}[result] || "violet";
  const verdict = {
    matched:choose("Correct","सही","ശരിയാണ്"),
    revisit:choose("Check again","फिर से देखें","വീണ്ടും നോക്കാം"),
    explained:choose("Explained","हिसाब","കണക്ക്"),
  }[result];
  const n = amount(budget);
  const left = amount(Math.abs(balance || 0));
  const count = previous || due;
  const payments = choose(count + " payments",count + " किस्तें",count + " തവണ");
  reaction(tone, verdict ? payments + " · " + verdict : payments,
    verdict ? left + gap : count + " × " + amount(loan.instalment), count);
  if (stage === "done") {
    heading(left, gap + choose(".","।","."));
    const total = previous * loan.instalment;
    const a = amount(total - loan.instalment), b = amount(total);
    $("copy").append(choose(
      (result === "matched" ? "You spotted it. " : "") + "A fifth due date takes the month from " + a + " to " + b + ". Her budget is still " + n + ".",
      "पाँचवीं किस्त से महीने का भुगतान " + a + " से बढ़कर " + b + " हो गया। बजट अब भी " + n + " है।",
      "അഞ്ചാം തവണ കൂടി വരുമ്പോൾ ആകെ അടവ് " + a + " ൽ നിന്ന് " + b + " ആകുന്നു. ബജറ്റ് ഇപ്പോഴും " + n + " തന്നെ."));
    $("actions").append(button(choose("Compare endings","दोनों अंत देखें","അവസാനങ്ങൾ നോക്കാം") + " →", () => openScene(3), "primary"),
      link(choose("See the calendar","कैलेंडर देखें","കലണ്ടർ കാണാം"),$("guide").href + "#calendar"));
    return;
  }
  if (previous) {
    heading(choose("And with ","और ","ഇനി "),choose("five?","पाँच?","അഞ്ച്?"));
    $("copy").append(choose(
      (result === "matched" ? "Right. " : "") + "Four payments leave " + left + ". Will " + n + " still cover five?",
      "चार किस्तों के बाद " + left + " बचेंगे। क्या पाँच के लिए भी " + n + " काफ़ी हैं?",
      "നാല് തവണ അടച്ചാൽ " + left + " ബാക്കി. അഞ്ച് തവണയ്ക്ക് " + n + " തികയുമോ?"));
  } else {
    heading(choose("Will ","क्या ",""), n + choose(" do?"," काफ़ी हैं?"," തികയുമോ?"));
    $("copy").append(choose("After essentials, she has " + n + ". Can she cover four weekly payments?",
      "ज़रूरी खर्च के बाद " + n + " बचे। क्या चार हफ़्तों की किस्तें चुकाई जा सकती हैं?",
      "അവശ്യ ചെലവുകൾ കഴിഞ്ഞ് " + n + " ബാക്കി. നാല് ആഴ്ചത്തെ അടവിന് തികയുമോ?"));
  }
  const weeks = element("div", "", "weeks");
  for (let i=0; i<due; i++) {
    const tile = element("span", amount(loan.instalment));
    tile.style.setProperty("--i", i);
    weeks.append(tile);
  }
  $("copy").append(weeks);
  for (const [text, question] of [[choose("Enough","काफ़ी","തികയും"),"enough"],[choose("Short","कम","തികയില്ല"),"short"],
    [choose("Show me","समझाएँ","കാണിക്കൂ"),"show me"]]) {
    $("actions").append(button(text, () => openScene(2, {question, month_stage:stage}), "secondary"));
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
  notice(choose("Tab storage is blocked. Open the downloaded sample using Verify receipt.","डाउनलोड की गई रसीद जाँचें।","ഡൗൺലോഡ് ചെയ്ത രസീത് പരിശോധിക്കുക."));
}

function ending(result, name) {
  const verdicts = {given:choose("Agreed","सहमत","സമ്മതിച്ചു"),declined:choose("Declined","इनकार","നിരസിച്ചു"),
    deferred:choose("Later","बाद में","പിന്നീട്"),not_given:choose("No agreement","सहमति नहीं","സമ്മതമില്ല")};
  const hold = result.flags.includes("HOLD_REVIEW");
  const slip = element("div", "", "ending");
  const separator = lang() === "ml" ? " " : "” “";
  const quote = element("p", "“" + (result.lead ? result.lead + separator : "") + result.line + "”");
  quote.lang = lang();
  slip.append(element("small", name + " · " + result.after + choose("/5 facts","/5 बातें","/5 കാര്യങ്ങൾ")),
    element("div", hold ? choose("Private review","निजी समीक्षा","സ്വകാര്യ പരിശോധന") : verdicts[result.consent], "verdict"), quote);
  if (result.receipt) {
    const check = button(choose("Verify receipt","रसीद जाँचें","രസീത് പരിശോധിക്കുക") + " ↗", () => verify(result.receipt));
    check.setAttribute("aria-label", choose("Verify receipt for " + name, name + " की रसीद जाँचें", name + " എന്നതിന്റെ രസീത് പരിശോധിക്കുക"));
    slip.append(check);
  } else slip.append(element("span", choose("Receipt unavailable","रसीद उपलब्ध नहीं","രസീത് ലഭ്യമല്ല"), "fine"));
  return slip;
}

function compare([base, other], selected) {
  const demand = other.flags.includes("HOLD_REVIEW");
  heading(demand ? choose("Same yes. ","वही हाँ। ","ഒരേ സമ്മതം. ") : choose("Same facts. ","वही बातें। ","ഒരേ വിവരങ്ങൾ. "),
    choose("Different ending.","अलग नतीजा।","വേറെ ഫലം."));
  const summary = demand ? choose("In the replay she reports a demand for extra money. Her yes cannot clear the concern. A person needs to review it privately.",
    "इस बार उसने बताया कि उससे अलग से पैसे माँगे गए। उसकी हाँ से यह चिंता दूर नहीं होती। किसी को निजी तौर पर जाँच करनी होगी।",
    "കൂടുതൽ പണം ആവശ്യപ്പെട്ടെന്ന് അവൾ പറയുന്നു. സമ്മതം പറഞ്ഞാലും പരാതി നിലനിൽക്കും. ഒരാൾ സ്വകാര്യമായി പരിശോധിക്കണം.")
    : selected === "decline" ? choose("She can understand every term and still refuse the loan.",
      "वह सारी शर्तें समझकर भी लोन से इनकार कर सकती है।","എല്ലാ നിബന്ധനകളും മനസ്സിലായാലും അവൾക്ക് വായ്പ നിരസിക്കാം.")
    : choose("She wants time. Her decision can wait.","उसे समय चाहिए। वह बाद में तय कर सकती है।","അവൾക്ക് സമയം വേണം. തീരുമാനം പിന്നീടാകാം.");
  const pair = element("div", "", "versus");
  pair.append(ending(base,choose("Original","पहले","ആദ്യം")), ending(other,choose("Replay","इस बार","വീണ്ടും കേട്ടത്")));
  $("copy").append(summary, pair);
  // The rings track recall alone. A separate amber halo flags the review, never a refusal.
  const choice = demand ? choose("Private review","निजी समीक्षा","സ്വകാര്യ പരിശോധന")
    : selected === "decline" ? choose("Her choice","उसका फ़ैसला","അവളുടെ തീരുമാനം") : choose("Her time","उसका समय","അവളുടെ സമയം");
  reaction(demand ? "review" : "green",choice,other.after + choose("/5 facts","/5 बातें","/5 കാര്യങ്ങൾ"),other.after);
  for (const [id,name] of [["pressure",choose("Extra demand","अलग से पैसे","അധിക പണം")],
    ["decline",choose("Refusal","इनकार","നിരസിക്കൽ")],["later",choose("More time","और समय","കൂടുതൽ സമയം")]]) {
    const option = button(name, () => openScene(3, {ending:id}), "preset");
    option.setAttribute("aria-pressed", String(selected === id));
    $("actions").append(option);
  }
  $("actions").append(link(choose("Try your own reply","अपना जवाब आज़माएँ","സ്വന്തം മറുപടി പറയാം") + " →","/lab?lang=" + lang()));
}

// Keep real sections in the document, with one player and one active financial example.
// Reserve an expanded chapter's height while it scrolls off screen on a narrow phone.
function mount(number, mode) {
  // Moving the language selector into the chapter can shorten a tall translated cover.
  // Hold its height during the crossing so the scroll threshold cannot move underneath us.
  if (!current && number) panels[0].style.minHeight = panels[0].offsetHeight + "px";
  if (!number) panels[0].style.minHeight = "";
  if (number !== current && current) {
    const old = panels[current];
    old.style.minHeight = "max(100svh," + old.offsetHeight + "px)";
    old.querySelector(".preview").hidden = false;
  }
  current = number;
  const panel = panels[number];
  if (number) {
    panel.append($("scene"));
    panel.querySelector(".preview").hidden = true;
    panel.style.minHeight = "";
  }
  document.body.classList.toggle("inside",Boolean(number));
  $("scene").hidden = !number;
  sceneArt(number);
  fitPanels();
  if (mode !== "scroll") {
    window.scrollTo(0,panel.offsetTop);
    history.replaceState(null,"",number ? "#" + panel.id : location.pathname + location.search);
  }
}

function cover(mode) {
  stop();
  active = null;
  $("cover").querySelector(".row").append($("languageControl"));
  mount(0,mode);
  if (mode !== "scroll") $("playStory").focus({preventScroll:true});
}

function sceneArt(number) {
  reaction();
  for (const [i, node] of chapters.entries()) {
    if (i + 1 === number) node.setAttribute("aria-current","step");
    else node.removeAttribute("aria-current");
  }
  for (const img of $("art").querySelectorAll("img")) {
    img.classList.toggle("visible", img.dataset.still === ["call","cash","rain","call"][number]);
  }
}

async function openScene(number, options = {}, mode = "play") {
  const preserveLanguage = document.activeElement === $("language");
  stop();
  turn = memories[number] = options;
  const owner = active = new AbortController();
  const timeout = setTimeout(() => owner.abort(), 8000);
  const language = lang();
  $("chapter").textContent = "0" + number + " / " + choose(...titles[number-1]);
  if (!$("languages").children.length) $("languages").append($("languageControl"));
  mount(number,mode);
  $("loading").hidden = false;
  $("frame").setAttribute("aria-busy","true");
  $("frame").classList.remove("entered");
  $("headline").replaceChildren();
  $("copy").replaceChildren();
  $("actions").replaceChildren();
  $("frame").hidden = true;
  $("note").textContent = number === 3 ? choose("Synthetic sessions · Text only · No loan is issued","काल्पनिक बातचीत · सिर्फ़ पाठ · कोई लोन जारी नहीं होता","മാതൃകാ സംഭാഷണം · എഴുത്ത് മാത്രം · വായ്പ നൽകുന്നില്ല")
    : choose("Synthetic voice · Mic off · Sample loan A","कृत्रिम आवाज़ · माइक बंद · उदाहरण A","കൃത്രിമ ശബ്ദം · മൈക്ക് ഓഫ് · മാതൃക A");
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
      narrate(result, mode === "play");
    }
  } catch {
    if (active !== owner) return;
    owner.abort();
    heading(choose("Scene ","अध्याय ","ഈ ഭാഗം "), choose("unavailable.","उपलब्ध नहीं।","ലഭ്യമല്ല."));
    $("copy").textContent = choose("Check the connection to Samjho or open another chapter.","नेटवर्क जाँचें या दूसरा अध्याय खोलें।","ഇന്റർനെറ്റ് പരിശോധിക്കുക അല്ലെങ്കിൽ മറ്റൊരു ഭാഗം തുറക്കുക.");
    $("actions").replaceChildren(button(choose("Try again","फिर कोशिश करें","വീണ്ടും ശ്രമിക്കുക"), () => openScene(number, options), "primary"));
    $("note").textContent = "";
  } finally {
    clearTimeout(timeout);
    if (active === owner) {
      $("frame").setAttribute("aria-busy","false");
      $("frame").hidden = false;
      $("loading").hidden = true;
      $("frame").classList.add("entered");
      if (!preserveLanguage && mode !== "scroll") $("headline").focus({preventScroll:true});
    }
  }
}

$("back").onclick = () => cover("click");
$("playStory").onclick = () => openScene(1);
for (const [i,node] of chapters.entries()) node.onclick = e => {e.preventDefault();openScene(i+1,{}, "silent");};
$("scrollCue").onclick = e => {
  e.preventDefault();
  if (matchMedia("(prefers-reduced-motion: reduce)").matches || document.body.classList.contains("frozen")) {
    openScene(1,{}, "silent");
    return;
  }
  // Let the normal scroll listener choose the scene, including if interrupted.
  window.scrollTo({top:panels[1].offsetTop, behavior:"smooth"});
};
function syncLanguage() {
  for (const [id,path] of [["live","stage"],["guide","guide"],["lab","lab"]]) {
    $(id).href = "/" + path + "?lang=" + lang();
  }
  $("invest").href = "/invest?lang=" + lang();
  translate();
}
const initial = new URLSearchParams(location.search).get("lang");
if (["en","hi","ml"].includes(initial)) $("language").value = initial;
syncLanguage();
window.addEventListener("pageshow", syncLanguage);
$("language").onchange = () => {
  syncLanguage();
  if (current) openScene(current, turn, "silent");
  else reaction();
};

let scrolling = false;
function followScroll() {
  scrolling = false;
  const line = scrollY + innerHeight * .5;
  const target = panels.reduce((n,p,i) => p.offsetTop <= line ? i : n, 0);
  if (target !== current) {
    if (target) openScene(target,memories[target], "scroll");
    else cover("scroll");
  }
  // On a phone a long explanation can scroll up over the art. Quiet it as text arrives.
  const distance = scrollY <= panels[1].offsetTop ? 0 : scrollY - panels[target].offsetTop;
  document.body.style.setProperty("--scene-fade",String(Math.max(0,1-Math.abs(distance)/140)));
}
addEventListener("scroll", () => {
  if (!scrolling) requestAnimationFrame(followScroll);
  scrolling = true;
}, {passive:true});
function fitPanels() {
  for (const name of ["header","footer"]) {
    document.body.style.setProperty("--" + name, document.querySelector(name).offsetHeight + "px");
  }
}
const sizeWatch = new ResizeObserver(fitPanels);
for (const name of ["header","footer"]) sizeWatch.observe(document.querySelector(name));
fitPanels();
addEventListener("resize", () => {
  for (const panel of panels) panel.style.minHeight = "";
  fitPanels();
});
const anchor = panels.findIndex(node => "#" + node.id === location.hash);
if (anchor>0) openScene(anchor,{}, "silent");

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
  } catch { notice(choose("Full screen is unavailable in this browser.","पूरी स्क्रीन उपलब्ध नहीं।","പൂർണ്ണ സ്ക്രീൻ ലഭ്യമല്ല.")); }
};
document.addEventListener("fullscreenchange", syncScreen);
function syncScreen() {
  const full = Boolean(document.fullscreenElement);
  $("screen").title = full ? choose("Exit full screen","पूरी स्क्रीन बंद करें","തിരികെ") : choose("Full screen","पूरी स्क्रीन","പൂർണ്ണ സ്ക്രീൻ");
  $("screen").setAttribute("aria-label", $("screen").title);
  $("screen").querySelector("use").setAttribute("href", full ? "#shrink" : "#expand");
}
window.addEventListener("pagehide", () => clip.pause());
