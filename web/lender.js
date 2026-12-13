// Display only server-derived summaries, never the transcript or private case details.
const ist = new Intl.DateTimeFormat("en-GB", {timeZone:"Asia/Kolkata", timeStyle:"medium"});
const answers = {green:"In range", amber:"Close", red:"Wrong", unclear:"Unclear"};
let all = [], selected = "", pendingLink = location.hash.slice(1), lastData = "", timer;
const needsAttention = row => row.status !== "Clear" || row.recovery === "unavailable";

function entry(row, fresh) {
  const button = el("button", "", "entry columns" + (fresh ? " fresh" : ""));
  button.dataset.id = row.session_id;
  const source = el("span", "");
  const live = row.label === "LIVE TEST";
  const time = live ? ist.format(new Date(row.at * 1000)) + " IST" : "At startup";
  source.append(el("b",row.label,"tag" + (live ? " live" : "")), el("small",time + " · " + row.channel));
  const score = el("span",row.first + "/5 → " + row.after + "/5","score");
  score.append(el("small","First → final"));
  const status = el("span","");
  const badge = row.recovery === "unavailable" ? "Storage failed" : row.status;
  status.append(el("span",badge,"badge " + (needsAttention(row) ? "amber" : "green")));
  const flags = row.flags.map(f => caseNames[f] || "Review");
  if (row.pending) flags.push("Open question");
  if (flags.length) status.append(el("small",flags.join(" · ")));
  button.append(source,score,el("span",row.decision,"choice"),status);
  button.setAttribute("aria-label", [row.label, time, row.channel, "Understood " + row.first +
    " first and " + row.after + " finally out of five", "Decision " + row.decision, badge, ...flags].join(", "));
  button.onclick = () => select(row,true);
  return button;
}

function select(row, move = false) {
  const changed = selected !== row.session_id;
  selected = row.session_id;
  show("detail");
  for (const button of $("rows").children) {
    button.setAttribute("aria-pressed",String(button.dataset.id === selected));
  }
  $("origin").textContent = row.label + " · " + row.channel;
  $("contact").textContent = row.borrower || "No number";
  $("verdict").textContent = "Decision · " + row.decision;
  $("proposal").textContent = row.proposal;
  $("action").replaceChildren(el("strong", row.handoff.owner), row.action + " No contact authorised.");
  $("action").className = needsAttention(row) ? "" : "clear";
  show("recovery", row.recovery !== "off");
  $("recovery").textContent = row.recovery === "saved"
    ? "Encrypted handoff saved at close. Check a step to confirm it still matches."
    : row.recovery === "unavailable" ? "Status at close · " + row.status : "";
  $("facts").replaceChildren();
  let rounds = 0;
  for (const [key, fact] of Object.entries(row.facts)) {
    const line = el("div","","factLine");
    line.append(el("span",labels[key]),el("span",answers[fact.first] || "Unasked",fact.first),
      el("span",answers[fact.status] || "Unasked",fact.status));
    $("facts").append(line);
    rounds += fact.rounds;
  }
  $("rounds").textContent = rounds + (rounds === 1 ? " extra explanation" : " extra explanations") +
    " · " + row.pending + (row.pending === 1 ? " open question" : " open questions");
  $("seal").textContent = row.seal;
  if (changed) {
    resetStep();
    $("result").textContent = "";
    $("verify").disabled = false;
  }
  if (move) {
    history.replaceState(null,"","#" + row.session_id);
    if (matchMedia("(max-width:965px)").matches) {
      $("verdict").focus({preventScroll:true});
      $("detail").scrollIntoView({block:"start"});
    }
  }
}

function render() {
  const f = $("filter").value;
  const rows = all.filter(r => !f || (f === "needs" ? needsAttention(r) :
    f === "live" ? r.label === "LIVE TEST" : r.flags.includes(f)));
  $("match").textContent = rows.length + " of " + all.length + " sessions · Newest first";
  const prev = new Map(Array.from($("rows").children, b => [b.dataset.id,b]));
  const ids = new Set(rows.map(r => r.session_id));
  for (const [id,b] of prev) if (!ids.has(id)) b.remove();
  // Keep existing nodes in place so refreshes never steal keyboard focus.
  rows.forEach((r,i) => {
    if (!prev.has(r.session_id)) {
      $("rows").insertBefore(entry(r, prev.size > 0 && !f), $("rows").children[i] || null);
    }
  });
  show("empty",!rows.length);
  show("detail",rows.length > 0);
  const linked = pendingLink && rows.find(r => r.session_id === pendingLink || r.scenario === pendingLink);
  if (pendingLink && !linked) notice("The linked session is unavailable. Showing the current queue.");
  if (rows.length) {
    const active = linked || rows.find(r => r.session_id === selected) || rows[0];
    select(active,Boolean(linked));
    if (linked && !matchMedia("(max-width:965px)").matches) {
      $("rows").querySelector('[aria-pressed="true"]').scrollIntoView({block:"nearest"});
    }
  }
  pendingLink = "";
}

function locked() {
  resetStep();
  $("pilot").open = false;
  clearTimeout(timer);
  show("review",false);
  show("insights",false);
  show("accessForm");
  $("rows").replaceChildren();
  $("facts").replaceChildren();
  for (const id of ["origin","contact","verdict","proposal","action","rounds","seal","result","live",
                    "synthetic","attention","match","recovery"]) $(id).textContent = "";
  all = [];
  access = lastData = selected = "";
  stored("samjho_k","");
  $("sync").textContent = "Locked";
  notice("This page needs its access code.");
  $("key").focus();
}

function headers() { return access ? {"X-Samjho-Key":access} : {}; }
let stepVersion = 0;
function resetStep(close = true) {
  stepVersion++;
  $("checkStep").disabled = false;
  $("stepOutcome").textContent = "";
  $("stepOutcome").dataset.ok = "false";
  if (close) {
    $("handoff").open = false;
    $("tryStep").reset();
  }
}
$("nextStep").onchange = () => resetStep(false);
$("tryStep").onsubmit = async e => {
  e.preventDefault();
  resetStep(false);
  const version = stepVersion, id = selected;
  const output = $("stepOutcome");
  const body = {seal: $("seal").textContent, step: $("nextStep").value};
  $("checkStep").disabled = true;
  output.textContent = "Checking the sealed record…";
  try {
    const data = await api("/api/records/" + encodeURIComponent(id) + "/handoff", body, headers());
    if (version !== stepVersion || selected !== id) return;
    const ok = data.valid && data.allowed && data.contact === false && data.step === body.step;
    output.dataset.ok = String(ok);
    output.textContent = (ok ? "Matches the record. " : "Blocked. ") + data.owner + " · " + data.decision +
      ". " + data.action + " No contact authorised.";
  } catch (err) {
    if (version !== stepVersion || selected !== id) return;
    if (err.status === 403) return locked();
    output.textContent = "Cannot verify this case. Stop and check the original.";
  } finally {
    if (version === stepVersion) $("checkStep").disabled = false;
  }
};
async function refresh() {
  clearTimeout(timer);
  try {
    const data = await api("/api/records?limit=500",undefined,headers());
    if (access) stored("samjho_k",access);
    show("accessForm",false);
    show("review");
    $("sync").textContent = "Updating every 1.5 s";
    notice();
    const key = data.rows.map(r => r.session_id).join(",");
    if (!key || lastData !== key) {
      lastData = key;
      all = data.rows;
      $("live").textContent = data.live;
      $("synthetic").textContent = data.synthetic;
      $("attention").textContent = all.filter(needsAttention).length;
      render();
      window.refreshInsights?.();
    }
  } catch (err) {
    if (err.status === 403) return locked();
    $("sync").textContent = "Offline";
    notice("Cannot refresh the queue. Retrying automatically.");
  }
  timer = setTimeout(refresh,1500);
}

$("print").onclick = () => window.print();
$("filter").onchange = render;
$("clearFilter").onclick = () => { $("filter").value = ""; render(); $("filter").focus(); };
$("return").onclick = e => {
  e.preventDefault();
  $("rows").querySelector('[aria-pressed="true"]')?.focus();
};
$("accessForm").onsubmit = async e => {
  e.preventDefault();
  access = $("key").value.trim();
  $("key").value = "";
  $("accessForm").inert = true;
  await refresh();
  $("accessForm").inert = false;
  if ($("review").hidden) $("key").focus();
  else $("filter").focus();
};
$("verify").onclick = async () => {
  const id = selected;
  $("verify").disabled = true;
  $("result").textContent = "Checking...";
  $("result").className = "";
  try {
    const result = await api("/api/records/" + encodeURIComponent(id) + "/verify",{},headers());
    if (selected !== id) return;
    const valid = result.valid && result.seal === $("seal").textContent;
    $("result").textContent = valid ? "VALID" : "TAMPERED";
    $("result").className = valid ? "valid" : "red";
  } catch (err) {
    if (err.status === 403) return locked();
    if (selected === id) $("result").textContent = "Check unavailable";
  } finally {
    if (selected === id) $("verify").disabled = false;
  }
};
refresh();
