// This panel receives counts only. It never reads the selected case or the session list.
(() => {
  const root = $("insights");
  const groups = {live: "Live tests", synthetic: "Synthetic"};
  const suggestions = {
    cash_in_hand: "Say how much reaches her hand. Then subtract the fee and insurance aloud from the loan amount.",
    deductions: "Name the fee and insurance separately, then add them up before asking how much comes off.",
    instalment: "Give the amount of one payment on its own before explaining the full repayment.",
    frequency: "Use two payment dates as an example, then ask how often a payment is due.",
    total: "Multiply one payment by the number of payments, then ask how much she repays in all.",
  };
  const columns = {
    first_right: "Right first",
    repaired: "Right after repeat",
    prompted: "Other correction",
    unresolved: "Unresolved",
    never_asked: "No check",
  };
  let data, selected, generation = 0;

  const details = document.createElement("details");
  const summary = document.createElement("summary");
  const source = el("span", "", "tag");
  const headline = el("span", "", "insight-headline");
  summary.append(el("strong", "What to explain again"), source, headline);
  const body = el("div", "", "insight-body");
  const controls = el("div", "", "insight-controls");
  controls.setAttribute("role", "group");
  controls.setAttribute("aria-label", "Choose examples or live tests");
  const buttons = {};
  for (const key of Object.keys(groups)) {
    const button = el("button", groups[key]);
    button.type = "button";
    button.onclick = () => { selected = key; render(); };
    buttons[key] = button;
    controls.append(button);
  }
  controls.append(el("span", "All sessions you can see, before filters", "small"));
  const advice = el("p", "", "insight-advice");
  advice.setAttribute("role", "status");
  const table = document.createElement("table");
  table.setAttribute("aria-label", "Fact checks by first answer and final result");
  const header = table.createTHead().insertRow();
  for (const text of ["Loan fact", ...Object.values(columns)]) {
    const heading = el("th", text);
    heading.scope = "col";
    header.append(heading);
  }
  const rows = table.createTBody();
  const note = el("p", "", "small");
  const compare = el("button", "Try two explanations");
  compare.type = "button";
  body.append(controls, advice, compare, table, note);
  details.append(summary, body);

  const error = el("div", "", "insight-controls");
  const retry = el("button", "Try again");
  retry.type = "button";
  retry.onclick = () => window.refreshInsights();
  error.append(el("span", "Fact counts unavailable.", "small"), retry);
  error.hidden = true;
  root.append(details, error);

  function factRow(key, counts) {
    const row = rows.insertRow();
    const name = el("th", labels[key]);
    name.scope = "row";
    const bar = el("div", "", "insight-bar");
    bar.setAttribute("aria-hidden", "true");
    name.append(bar);
    row.append(name);
    const first = counts.asked ? counts.first_right + " of " + counts.asked : "No grade";
    for (const [kind, label] of Object.entries(columns)) {
      if (counts[kind]) {
        const part = el("span", "", kind);
        part.style.flexGrow = counts[kind];
        bar.append(part);
      }
      const value = kind === "first_right" ? first : counts[kind];
      const cell = row.insertCell();
      const caption = el("span", label);
      caption.setAttribute("aria-hidden", "true");
      cell.className = kind;
      cell.append(caption, el("b", value));
    }
  }

  function render() {
    const key = selected || (data.live.sessions ? "live" : "synthetic");
    const group = data[key];
    source.textContent = groups[key];
    source.className = "tag " + key;
    for (const [name, button] of Object.entries(buttons)) {
      button.setAttribute("aria-pressed", String(name === key));
      button.textContent = groups[name] + " (" + data[name].sessions + ")";
    }
    const focus = group.focus;
    compare.hidden = !focus;
    if (focus) {
      compare.textContent = "Hear two ways to explain " + labels[focus].toLowerCase();
      compare.onclick = () => window.openWording(focus);
    }
    if (focus) {
      const {missed, asked, repaired} = group.facts[focus];
      headline.textContent = labels[focus] + " · " + missed + " of " + asked + " missed it on the first try";
      const change = repaired ? repaired + " of " + missed + " improved after a repeat."
        : "No corrections after a repeat yet.";
      advice.textContent = suggestions[focus] + " " + change;
    } else if (!group.sessions) {
      headline.textContent = "No sessions yet";
      advice.textContent = key === "live"
        ? "Finish a test conversation to see its checks here."
        : "There are no synthetic examples in the current queue.";
    } else if (!Object.values(group.facts).some(f => f.asked)) {
      headline.textContent = "No recorded checks";
      advice.textContent = "These sessions ended before a fact was graded. There is no explanation to prioritise yet.";
    } else {
      headline.textContent = "No first misses recorded";
      advice.textContent = "All graded first answers were within tolerance. Try more examples before changing the explanation.";
    }
    rows.replaceChildren();
    table.hidden = note.hidden = group.sessions === 0;
    if (!group.sessions) return;
    for (const [fact, counts] of Object.entries(group.facts)) factRow(fact, counts);
    note.textContent = "Each bar covers the whole group. Right first includes rounded answers within tolerance. Other corrections happened "
      + "without a repeat for that fact. No check means no recorded grade. Small demo samples can mislead. Test any change with more people.";
  }

  window.refreshInsights = async () => {
    const request = ++generation;
    try {
      const result = await api("/api/insights", undefined, headers());
      if (request !== generation || $("review").hidden) return;
      data = result;
      render();
      root.hidden = details.hidden = false;
      error.hidden = true;
    } catch (err) {
      if (request !== generation || $("review").hidden) return;
      if (err.status === 403) return locked();
      details.hidden = true;
      error.hidden = root.hidden = false;
    }
  };
})();
