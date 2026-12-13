// The same server calculation drives every chart, explanation and voice answer.
(() => {
  "use strict";
  const initial = () => ({amount:1000,budget:6000,shock:false,quiz:null});
  let plan = initial(), speaking = false, pending = false, ready = false, loaded = false;
  let caption = "";
  const money = n => "₹" + n.toLocaleString("en-IN");
  const lang = () => $("language").value;
  const prompt = new URLSearchParams(location.search).get("lang");
  if (["en","hi"].includes(prompt)) $("language").value = prompt;

  function lock() {
    const busy = speaking || pending;
    for (const form of ["command","setBudget","setAmount","shortcuts","answers"]) {
      for (const control of $(form).querySelectorAll("button,input")) control.disabled = busy || !loaded;
    }
    for (const id of ["crash","reset"]) $(id).disabled = busy || !loaded;
    $("language").disabled = busy;
    $("talk").disabled = !ready || busy || !loaded;
    $("retry").disabled = busy;
    show("talk",!speaking);
    show("answers",Boolean(plan.quiz) && !speaking);
    show("shortcuts",!plan.quiz && !speaking);
    show("command",!speaking);
    $("privacy").textContent = speaking
      ? (lang() === "hi" ? "बोलिए तुलना करो, गिरावट दिखाओ, बजट, सवाल पूछो या बंद करो।" :
        "Say “Compare”, “Invest two thousand a month”, “Market crash”, “Check budget”, “Quiz me” or “Stop”.")
      : "Voice starts a fresh ₹1,000 example. Sarvam processes speech. Use fictional figures only.";
    if (speaking && plan.quiz) {
      $("privacy").textContent = lang() === "hi"
        ? "जवाब दीजिए या बोलिए “दोहराओ”, “सवाल छोड़ो” या “बंद करो”।"
        : "Answer, or say “Repeat”, “Exit quiz” or “Stop”.";
    }
  }

  function balance(id, n) {
    $(id).textContent = n === 0 ? "Exact fit" : money(Math.abs(n)) + (n < 0 ? " short" : " left");
    $(id).className = n < 0 ? "loss" : "gain";
  }

  function render(model, resetChart) {
    $("amount").value = plan.amount;
    $("budget").value = plan.budget;
    $("paid").textContent = money(model.contributed);
    window.drawSipChart($("chart"), model, resetChart);
    for (const item of model.paths) {
      $(item.id+"Held").textContent = item.holdings[11].toLocaleString("en-IN",{maximumFractionDigits:2}) + " units";
      $(item.id+"Value").textContent = money(item.value);
      const change = $(item.id+"Delta");
      change.className = item.delta < 0 ? "loss" : "gain";
      change.textContent = money(Math.abs(item.delta)) + (item.delta < 0 ? " loss" : item.delta ? " gain" : " change");
    }
    $("endText").textContent = plan.shock
      ? "After purchase 12, both fall to ₹80 per unit. No new units are bought."
      : "Both end at ₹100. Dip bought more units at lower prices.";
    $("crash").textContent = plan.shock ? "Undo the drop" : "Drop both by 20%";
    $("crash").setAttribute("aria-pressed",String(plan.shock));
    $("intro").nextElementSibling.textContent = plan.shock
      ? "Both funds started at ₹100. After the last purchase they fell from ₹100 to ₹80. Did the monthly plan prevent a loss?"
      : "Both funds start and finish at ₹100 per unit. Put in the same sum every month. Would you get the same result?";
    for (const [id,k] of [["four",4],["five",5]]) {
      $(id+"Math").textContent = money(plan.budget) + " − " + money(plan.amount) + " − " + k + " × " + money(model.weekly);
      balance(id, model[id]);
    }
    const units = plan.quiz === "units";
    $("yes").textContent = units ? "More units" : "Yes";
    $("no").textContent = units ? "Fewer units" : "No";
    $("runwayTitle").textContent = model.four >= 0 && model.five < 0
      ? "A fifth payment changes the answer." : "Can the same month cover both?";
  }

  function receive(ev) {
    if (ev.type === "invest") {
      loaded = true;
      plan = ev.plan;
      const names = {risk:"Quick check · 1 of 2",correct:"Quick check · 2 of 2",units:"Quick check · 2 of 2",
        retry:"Try again",complete:"Practice complete",boundary:"Practice only",budget:"Cash flow",
        crash:"Market drop",compare:"Two paths",stop:"Practice stopped",private:"Keep it fictional"};
      $("topic").textContent = names[ev.intent] || "Samjho";
      render(ev.model, ev.intent === "start");
      // Use the same server values as the spoken reply, in a shorter visual caption.
      caption = "";
      if (ev.intent === "compare" || ev.intent === "crash") {
        const [a,b] = ev.model.paths;
        caption = money(ev.model.contributed) + " invested per path. At " + money(a.end_nav) +
          " per unit, Dip is worth " + money(a.value) + " and Rally " + money(b.value) +
          ". Lower prices bought more units. Profit is never guaranteed.";
      } else if (ev.intent === "budget") {
        caption = "From " + money(plan.budget) + " after essentials, set aside " + money(plan.amount) +
          " for the example SIP. With four loan payments, " + $("four").textContent +
          ". With five, " + $("five").textContent + ". Each month starts fresh.";
      }
      lock();
    } else if (ev.type === "say") {
      $("response").textContent = lang() === "en" && caption ? caption : ev.text;
      $("response").lang = lang();
      $("translation").textContent = ev.en;
      show("translation",lang() !== "en");
    } else if (ev.type === "case") notice("Speech is unavailable. You can still type a practice question.");
  }
  window.samjhoHandleEvent = receive;

  async function ask(question, next = plan) {
    if (pending || speaking) return;
    const keep = document.activeElement;
    const showReply = keep?.closest("#command,#shortcuts,#answers");
    if (loaded && /^(repeat|again|फिर से|दोहराओ)[.!?।]*$/iu.test(question)) {
      $("question").value = "";
      $("answerBox").scrollIntoView({block:"nearest"});
      return;
    }
    pending = true;
    lock();
    notice();
    show("retry",false);
    try {
      const data = await api("/api/invest",{...next, lang:lang(), question});
      data.events.forEach(receive);
      $("question").value = "";
    } catch {
      notice("Could not refresh the example. Check the connection and the amounts, then try again.");
      $("amount").value = plan.amount;
      $("budget").value = plan.budget;
      show("retry");
    } finally {
      pending = false;
      lock();
      if (keep && document.activeElement === document.body && keep !== document.body) {
        const target = keep.offsetParent ? keep : plan.quiz ? $("yes") : $("question");
        target.focus({preventScroll:true});
      }
      if (showReply) ($("retry").hidden ? $("answerBox") : $("retry")).scrollIntoView({block:"nearest"});
    }
  }

  for (const item of $("shortcuts").querySelectorAll("button")) item.onclick = () => ask(item.dataset.query);
  $("command").onsubmit = e => {
    e.preventDefault();
    const q = $("question").value.trim();
    if (q) ask(q);
  };
  $("setAmount").onsubmit = e => {
    e.preventDefault();
    ask("Compare",{...plan,amount:$("amount").valueAsNumber,quiz:null});
  };
  $("setBudget").onsubmit = e => {
    e.preventDefault();
    ask("Check budget",{...plan,budget:$("budget").valueAsNumber,quiz:null});
  };
  $("reset").onclick = () => ask("Reset",initial());
  $("crash").onclick = () => ask(plan.shock ? "Reset market" : "Market crash",{...plan,quiz:null});
  for (const id of ["yes","no"]) $(id).onclick = () => ask($(id).textContent);
  $("skipQuiz").onclick = () => ask("Compare",{...plan,quiz:null});
  $("retry").onclick = () => ask("Compare",{...plan,quiz:null});
  $("language").onchange = () => ask("Compare",{...plan,quiz:null});
  $("talk").onclick = async () => {
    if (!ready || pending || speaking) return;
    speaking = true;
    notice();
    lock();
    $("question").value = "";
    try {
      await window.samjhoVoice.start(lang(),"","invest");
    } catch {
      notice("The microphone did not start. Check permission or type a practice question.");
    } finally {
      speaking = window.samjhoVoice.active();
      lock();
    }
  };
  new MutationObserver(() => {
    if (speaking && !window.samjhoVoice.active() && $("voiceEnd").hidden) {
      speaking = false;
      lock();
    }
  }).observe($("status"),{childList:true});
  window.addEventListener("pagehide", () => { if (speaking) window.samjhoVoice.stop("Session ended."); });
  async function init() {
    lock();
    await ask("Compare");
    ready = await api("/api/status").then(s=>s.voice.ready).catch(()=>false);
    $("status").textContent = ready ? "Mic available" : "Mic offline · Try typing";
    lock();
  }
  init();
})();
