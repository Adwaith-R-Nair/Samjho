"use strict";

// A call can only start with a seeded ID or a token returned after a successful check.
const choices = new Map();
let checked = null, canSpeak = false, defaultLoan = "";
const loanKey = () => $("loan").value;
const rupees = n => "₹" + n.toLocaleString("en-IN");

function setLoanAvailability(ready, requireKey) {
  canSpeak = ready;
  $("mic").disabled = !canSpeak || choices.get(loanKey())?.source === "typed";
  show("statementCode",requireKey);
}

function choose() {
  const key = loanKey();
  const data = choices.get(key);
  const sample = key === defaultLoan;
  const title = data.source === "typed" ? "Typed KFS" : "Sample loan";
  const typed = data.source === "typed";
  $("mic").disabled = typed || !canSpeak;
  $("mic").title = typed ? "Browser mic uses the two samples only." : "";
  $("mlOption").disabled = typed;
  if (typed && $("language").value === "ml") {
    $("language").value = "hi";
    notice("Typed statements support Hindi or English. Choose a sample to use Malayalam.");
  }
  $("language").onchange?.();
  $("loanCaption").textContent = [title,rupees(data.sanctioned),data.instalments + " weeks"].join("  /  ");
  $("termsTitle").textContent = data.id + " · Synthetic";
  $("termsPreview").textContent = rupees(data.cash_in_hand) + " paid out after " + rupees(data.deductions) +
    " in deductions. " + data.instalments + " weekly payments of " + rupees(data.instalment) +
    " total " + rupees(data.total) + (typed ? ". Use Hindi or English by phone or text." : ".");
  show("walkthrough",sample);
  show("terms",!sample);
}

function addChoice(key, data) {
  choices.set(key,data);
  const label = data.source === "typed" ? "Typed · " + data.id :
    rupees(data.sanctioned) + " · " + data.instalments + " weeks";
  $("loan").add(new Option(label,key));
}

$("loan").onchange = choose;
$("useDefault").onclick = () => { $("loan").value = defaultLoan; choose(); };
api("/api/loans").then(data => {
  defaultLoan = data[0].id;
  for (const loan of data) addChoice(loan.id,loan);
  const requested = new URLSearchParams(location.search).get("loan");
  $("loan").value = choices.has(requested) ? requested : defaultLoan;
  choose();
  if (!$("start").hidden) show("loanTools");
}).catch(() => notice("Loan picker unavailable. The first sample still works. Reload to retry."));

function clearCheck() {
  checked = null;
  show("accept",false);
  show("check");
  show("feedback",false);
}
function fillExample(wrong) {
  clearCheck();
  const fields = {loan_id:"KFS-DEMO-1",lender:"Demo lender",sanctioned:"30,000",processing_fee:600,
    insurance:400,net_disbursed:wrong ? "28,500" : "29,000",instalment:685,instalments:50,
    total_repayable:"34,250",apr_percent:"35.0"};
  for (const [key,value] of Object.entries(fields)) $("kfs").elements.namedItem(key).value = value;
}

$("checkKfs").onclick = () => {
  fillExample(false);
  $("kfsKey").value = access;
  $("statement").showModal();
  $("statement").scrollTop = 0;
};
$("statement").onclose = () => { $("kfsKey").value = ""; clearCheck(); };
$("statement").oncancel = event => { if ($("kfs").inert) event.preventDefault(); };
$("closeKfs").onclick = () => $("statement").close();
$("correct").onclick = () => fillExample(false);
$("incorrect").onclick = () => fillExample(true);
$("kfs").oninput = clearCheck;
$("kfs").onsubmit = async event => {
  event.preventDefault();
  const fields = Object.fromEntries(new FormData($("kfs")));
  fields.k = $("kfsKey").value.trim();
  fields.frequency = "weekly";
  const feedback = $("feedback");
  $("kfs").inert = true;
  $("check").textContent = "Checking...";
  feedback.className = "red";
  try {
    const data = await api("/api/kfs/check",fields);
    if (!$("statement").open) return;
    if (data.ok) {
      checked = data;
      if (fields.k) { access = fields.k; stored("samjho_k",access); }
      feedback.className = "valid";
      feedback.replaceChildren(el("strong","The figures reconcile. Loan ready."),
        el("span",rupees(data.facts.cash_in_hand) + " paid out · " + rupees(data.facts.total) +
          " to repay · Statement hash " + data.kfs_sha256.slice(0,12)));
      show("check",false);
      show("accept");
    } else {
      feedback.replaceChildren(el("strong",data.headline), ...data.reasons.map(r => el("div",r.message)));
    }
  } catch (err) {
    if (err.status === 403) show("statementCode");
    feedback.textContent = err.message || "Cannot check figures. Please retry.";
  } finally {
    $("kfs").inert = false;
    $("check").textContent = "Check figures";
    show("feedback");
    if ($("statement").open) (checked ? $("accept") : $("check")).focus();
  }
};
$("accept").onclick = () => {
  if (!checked) return;
  for (const opt of Array.from($("loan").options)) {
    if (choices.get(opt.value).source === "typed") { choices.delete(opt.value); opt.remove(); }
  }
  addChoice(checked.loan,checked.facts);
  $("loan").value = checked.loan;
  choose();
  $("statement").close();
  $("loan").focus();
};
