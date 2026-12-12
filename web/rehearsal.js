// Optional operator observations. Only aggregate counts and the maximum reported
// latency per language and channel survive a new session in this tab.
(() => {
  "use strict";
  const key = "samjho_rehearsal_v1";
  const modes = ["Mic", "Phone"];
  const languages = {en:"English", hi:"Hindi", ml:"Malayalam"};
  const marks = ["unaided", "assisted", "failed", "unknown"];
  const toggle = $("countAttempts"), mark = $("attemptMark");
  const totals = $("attemptTotals"), warning = $("rehearsalWarning");
  let groups = {}, current = null, observed = "unknown", received = false;

  function restore() {
    toggle.checked = false;
    try {
      const data = JSON.parse(sessionStorage.getItem(key) || "null");
      if (!data) return;
      toggle.checked = data.enabled === true;
      for (const mode of modes) for (const lang of Object.values(languages)) {
        const name = mode + " · " + lang;
        const row = data.groups?.[name];
        if (!row || ![...marks, "records"].every(k => Number.isSafeInteger(row[k]) && row[k] >= 0)) continue;
        if (row.slowest !== null && !(Number.isSafeInteger(row.slowest) && row.slowest >= 0)) continue;
        const {unaided, assisted, failed, unknown, records, slowest} = row;
        groups[name] = {unaided, assisted, failed, unknown, records, slowest};
      }
    } catch {
      warning.hidden = false;
    }
  }

  function draw(save = true) {
    if (save) {
      try {
        if (toggle.checked || Object.keys(groups).length) {
          sessionStorage.setItem(key, JSON.stringify({enabled:toggle.checked, groups}));
        } else sessionStorage.removeItem(key);
      } catch {
        warning.hidden = false;
      }
    }
    mark.disabled = !current;
    mark.value = observed;
    const lines = Object.entries(groups).map(([name, group]) => {
      const count = marks.reduce((n, k) => n + group[k], 0);
      const latency = group.slowest === null ? "unavailable" : group.slowest + " ms";
      return [name, count + (count === 1 ? " attempt" : " attempts"),
        group.records + (group.records === 1 ? " record received" : " records received"),
        ...marks.map(k => group[k] + " " + k), "Slowest reported reply " + latency].join(" · ");
    });
    totals.textContent = lines.join("\n") || "No attempts counted.";
  }

  toggle.onchange = () => {
    current = null;
    observed = "unknown";
    draw();
  };
  $("clearAttempts").onclick = () => {
    groups = {};
    toggle.checked = false;
    toggle.onchange();
  };
  mark.onchange = () => {
    if (!current || !marks.includes(mark.value)) return;
    current[observed]--;
    observed = mark.value;
    current[observed]++;
    draw();
  };
  window.samjhoRehearsal = {
    start(mode, lang) {
      if (!toggle.checked) return;
      if (!["mic", "phone"].includes(mode) || !Object.hasOwn(languages, lang)) {
        current = null;
        observed = "unknown";
        draw(false);
        return;
      }
      const name = (mode === "mic" ? "Mic" : "Phone") + " · " + languages[lang];
      current = groups[name] ??= {unaided:0, assisted:0, failed:0, unknown:0, records:0, slowest:null};
      current.unknown++;
      observed = "unknown";
      received = false;
      draw();
    },
    record() {
      if (!current || received) return;
      received = true;
      current.records++;
      draw();
    },
    latency(ms) {
      if (!current || !Number.isSafeInteger(ms) || ms < 0 || ms <= (current.slowest ?? -1)) return;
      current.slowest = ms;
      draw();
    }
  };
  restore();
  draw(false);
})();
