// Synthetic sample A only. No case data, recorded speech, storage or result uploads.
(() => {
  const fact = $("pilotFact"), language = $("pilotLang"), status = $("pilotStatus");
  const prompt = {
    cash_in_hand: ["How much reaches you?", "हाथ में कितने रुपये आएँगे?"],
    deductions: ["How much is taken off at the start?", "शुरू में कुल कितने रुपये कटेंगे?"],
    instalment: ["How much is one payment?", "एक किस्त कितने रुपये की है?"],
    frequency: ["How often do you pay?", "कितने दिनों में एक किस्त देनी है?"],
    total: ["How much will you repay in all?", "कुल कितने रुपये लौटाने हैं?"],
  };
  for (const [key, label] of Object.entries(labels)) fact.add(new Option(label, key));
  let bank, loan, audio, blind, loading = false, answered = false;
  const tallies = new Map();
  const current = () => language.value + "/" + fact.value;
  const variants = () => bank[language.value][fact.value];
  const version = i => i ? "B" : "A";

  function stop() {
    const old = audio;
    audio = null;
    if (old) {
      old.pause();
      old.removeAttribute("src");
      old.load();
    }
  }

  function display() {
    stop();
    blind = undefined;
    answered = false;
    show("blindRound", false);
    show("pilotPair");
    fact.disabled = language.disabled = $("resetCounts").disabled = false;
    $("blindPlay").disabled = !bank;
    $("pilotPair").replaceChildren();
    if (!bank) return;
    const group = tallies.get(current());
    variants().forEach(({text, audio: url}, i) => {
      const card = el("div", "", "variant");
      const button = el("button", "Play " + version(i));
      button.type = "button";
      button.disabled = !url;
      button.onclick = () => play(i, false, button);
      const copy = el("p", text);
      copy.lang = language.value;
      const [right, missed, absent] = group?.[i] || [0, 0, 0];
      const total = right + missed + absent;
      const count = total ? right + " of " + total + " recalled · " + missed + " missed · " + absent + " no response"
        : "No rounds yet";
      card.append(button, copy, el("span", count, "small"));
      $("pilotPair").append(card);
      if (!url) $("blindPlay").disabled = true;
    });
  }

  function finishRound(score) {
    if (blind === undefined || (score !== null && !answered)) return;
    if (score !== null) {
      const counts = tallies.get(current()) || [[0, 0, 0], [0, 0, 0]];
      counts[blind][score]++;
      tallies.set(current(), counts);
      status.textContent = "Recorded one practice result for " + version(blind) + " on this device.";
    } else status.textContent = "Round discarded. Counts unchanged.";
    display();
    $("blindPlay").focus();
  }

  function play(index, random, button) {
    if (audio && !random) {
      const pause = button.dataset.playing;
      stop();
      clearPlaying();
      if (pause) { status.textContent = "Playback stopped."; return; }
    }
    const player = new Audio(variants()[index].audio);
    audio = player;
    if (random) {
      blind = index;
      answered = false;
      fact.disabled = language.disabled = $("resetCounts").disabled = $("blindPlay").disabled = true;
      show("pilotPair", false);
      show("blindRound");
      show("answerKey", false);
      $("pilotAsk").textContent = "Listen once. The question follows.";
      $("pilotAsk").lang = "en";
      $("discard").focus();
      for (const id of ["recalled", "missed", "noReply"]) $(id).disabled = true;
    } else {
      button.dataset.playing = version(index);
      button.textContent = "Stop " + version(index);
    }
    status.textContent = "Playing a synthetic example…";
    function fail() {
      if (player !== audio) return;
      display();
      status.textContent = "Audio unavailable. Read the examples below or try again. No score was recorded.";
    }
    player.onerror = fail;
    player.onended = () => {
      if (audio !== player) return;
      audio = null;
      clearPlaying();
      if (!random) { status.textContent = "Finished playing " + version(index) + "."; return; }
      const answer = fact.value === "frequency" ? "Once a week" : "₹" + loan[fact.value].toLocaleString("en-IN");
      $("pilotAsk").textContent = prompt[fact.value][language.value === "hi" ? 1 : 0];
      $("pilotAsk").lang = language.value;
      $("answerKey").textContent = "For the facilitator only · " + answer;
      show("answerKey");
      answered = true;
      for (const id of ["recalled", "missed", "noReply"]) $(id).disabled = false;
      status.textContent = "Ask the question without prompting. Mark the result, including a missing reply.";
      $("recalled").focus();
    };
    player.play().catch(fail);
  }

  function clearPlaying() {
    for (const b of $("pilotPair").querySelectorAll("[data-playing]")) {
      b.textContent = "Play " + b.dataset.playing;
      delete b.dataset.playing;
    }
  }

  async function load() {
    if (bank || loading) return;
    loading = true;
    try {
      const [sample, library] = await Promise.all([api("/api/guide"), api("/api/wording")]);
      loan = sample.examples[0];
      bank = library;
      status.textContent = "";
      display();
    } catch {
      bank = null;
      status.textContent = "Examples unavailable. Close and reopen to retry.";
    } finally { loading = false; }
  }

  function mode(cost) {
    display();
    status.textContent = "";
    show("costPanel", cost);
    show("wordPanel", !cost);
    $("wordMode").setAttribute("aria-pressed", String(!cost));
    $("costMode").setAttribute("aria-pressed", String(cost));
    if (!cost) load();
  }
  window.openWording = key => {
    if (blind !== undefined) { $("discard").focus(); return; }
    fact.value = key;
    $("pilot").open = true;
    mode(false);
    $("pilot").scrollIntoView();
    fact.focus({preventScroll:true});
  };
  $("pilot").ontoggle = () => {
    if ($("pilot").open) load();
    else { display(); status.textContent = ""; }
  };
  window.addEventListener("pagehide", stop);
  $("wordMode").onclick = () => mode(false);
  $("costMode").onclick = () => mode(true);
  fact.onchange = language.onchange = () => { display(); status.textContent = ""; };
  $("blindPlay").onclick = () => {
    stop();
    clearPlaying();
    play(crypto.getRandomValues(new Uint8Array(1))[0] % 2, true);
  };
  ["recalled", "missed", "noReply"].forEach((id, i) => { $(id).onclick = () => finishRound(i); });
  $("discard").onclick = () => finishRound(null);
  $("resetCounts").onclick = () => {
    tallies.delete(current());
    display();
    status.textContent = "Cleared this fact and language.";
  };

  const form = $("costPanel");
  const inputs = [...form.querySelectorAll("input")];
  const output = $("costResult");
  const startText = output.textContent;
  const money = new Intl.NumberFormat("en-IN", {style:"currency", currency:"INR"});
  function calculate(example = false) {
    $("costSource").textContent = example ? "Fictional example · No measured costs" : "Your estimates · This tab only";
    if (!inputs.every(field => field.validity.valid)) {
      output.textContent = inputs.some(f => f.value === "") ? startText : "Check the amounts and counts. Enter at least one completed check.";
      return;
    }
    const [started, done, call, other, minutes, rate] = inputs.map(f => f.valueAsNumber);
    if (done > started) { output.textContent = "Completed checks cannot exceed starts."; return; }
    const total = call + other + minutes * rate / 60;
    output.textContent = money.format(total / done) + " per completed check · " + money.format(total)
      + " total · " + done + " of " + started + " completed · " + (minutes / done).toFixed(1) + " staff min per check";
  }
  form.onsubmit = event => event.preventDefault();
  form.oninput = () => calculate();
  $("exampleCost").onclick = () => {
    const sample = [100, 80, 400, 20, 60, 300];
    inputs.forEach((input, i) => { input.value = sample[i]; });
    calculate(true);
  };
  form.onreset = () => {
    output.textContent = startText;
    $("costSource").textContent = "Local estimates only";
  };
})();
