// The only request from this page is for the server's public key.
"use strict";

const $ = id => document.getElementById(id);
const MAX_BYTES = 16 * 1024;
const MAX_FIGURE = 99_999_999;
const encoder = new TextEncoder();
const choices = {
  given: "Agreed", declined: "Declined", deferred: "Deferred", later: "Later",
  not_given: "No agreement recorded", stopped: "Stopped", incomplete: "Incomplete", not_started: "No decision"
};
const languages = {hi: "हिन्दी · Hindi", ml: "മലയാളം · Malayalam", en: "English"};
const figures = ["sanctioned", "fee", "insurance", "cash", "weekly", "weeks", "total"];
const fields = ["schema", "decision", "before", "after", "language", "mode", "seal", ...figures];
const reviewLabel = needed => needed === undefined ? "Review status unavailable" : needed ? "Needs a person" : "Clear";
const money = new Intl.NumberFormat("en-IN", {style:"currency", currency:"INR", maximumFractionDigits:0});
const keyHelp = "This page uses only the server’s public key. It rejects files that include their own key.";

function exactFields(object, names) {
  return object !== null && typeof object === "object" && !Array.isArray(object)
    && Object.keys(object).length === names.length && names.every(name => Object.hasOwn(object, name));
}

function decodeBase64(value, size) {
  if (typeof value !== "string") throw new Error();
  const raw = atob(value);
  if (raw.length !== size || btoa(raw) !== value) throw new Error();
  return Uint8Array.from(raw, c => c.charCodeAt(0));
}

function parseReceipt(text) {
  if (text.length > MAX_BYTES || encoder.encode(text).length > MAX_BYTES) throw new Error();
  const receipt = JSON.parse(text);
  if (!exactFields(receipt, ["document", "signature"])) throw new Error();
  const doc = receipt.document;
  // Legacy receipts omit the status. Never infer it from an agreement or a perfect score.
  const names = doc?.schema === 2 ? [...fields, "review_needed"] : fields;
  if (!exactFields(doc, names) || ![1, 2].includes(doc.schema) || !["synthetic","live test"].includes(doc.mode)
      || (doc.schema === 2 && typeof doc.review_needed !== "boolean")
      || typeof doc.language !== "string" || !Object.hasOwn(languages, doc.language)
      || typeof doc.decision !== "string" || !Object.hasOwn(choices, doc.decision)
      || typeof doc.seal !== "string" || !/^[a-f0-9]{64}$/.test(doc.seal)
      || ![doc.before, doc.after].every(n => Number.isInteger(n) && n >= 0 && n <= 5)
      || !figures.every(k => Number.isSafeInteger(doc[k]) && doc[k] > 0 && doc[k] <= MAX_FIGURE)
      || doc.cash + doc.fee + doc.insurance !== doc.sanctioned || doc.weekly * doc.weeks !== doc.total) {
    throw new Error();
  }
  // JSON.parse keeps the last duplicate field. Reject ambiguous files and float spellings.
  const structure = text.replace(/"(?:[^"\\]|\\.)*"|true|false/g, "");
  if (structure.split(":").length !== names.length + 3 || /[.eE-]/.test(structure)) throw new Error();
  decodeBase64(receipt.signature, 64);
  Object.freeze(doc);
  return Object.freeze(receipt);
}

async function serverKey() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 6500);
  try {
    const response = await fetch("/api/receipt-key", {
      cache:"no-store", redirect:"error", credentials:"omit", signal:controller.signal
    });
    if (!response.ok) throw new Error();
    const issuer = await response.json();
    if (!["temporary","configured"].includes(issuer.mode)) throw new Error();
    decodeBase64(issuer.key, 32);
    return issuer;
  } finally {
    clearTimeout(timer);
  }
}

function signedMessage(receipt) {
  // Match app.receipts._message. This schema has no nested or non-ASCII signed values.
  const json = JSON.stringify(receipt.document, Object.keys(receipt.document).sort());
  return encoder.encode("Samjho receipt v" + receipt.document.schema + "\n" + json);
}

async function verifySignature(receipt, issuer) {
  const message = signedMessage(receipt);
  const key = await crypto.subtle.importKey("raw", decodeBase64(issuer.key, 32), "Ed25519", false, ["verify"]);
  return crypto.subtle.verify("Ed25519", key, decodeBase64(receipt.signature, 64), message);
}

// Four rings, each with 64 strokes. A long stroke is a one, a short stroke a zero.
// This illustrates the message difference only, independently of the signature verdict.
async function drawChange(before, after) {
  const digest = async receipt => new Uint8Array(await crypto.subtle.digest("SHA-256", signedMessage(receipt)));
  const [a,b] = await Promise.all([digest(before),digest(after)]);
  let changes = 0;
  const bit = (bytes,i) => (bytes[i >> 3] >> (7 - i % 8)) & 1;
  for (const [id,bytes] of [["beforePrint",a], ["afterPrint",b]]) {
    const lines = [[],[]];
    for (let i=0; i<256; i++) {
      const ring = Math.floor(i/64);
      const radius = 17 + 21 * ring;
      const theta = (i % 64 + .5 * ring) * Math.PI / 32;
      const at = (r,angle) => (r * Math.sin(angle)).toFixed(2) + " " + (-r * Math.cos(angle)).toFixed(2);
      const tip = radius + (bit(bytes,i) ? 16 : 6);
      const end = theta + (ring % 2 ? -.11 : .11);
      const changed = id === "afterPrint" && bit(a,i) !== bit(b,i);
      if (changed) changes++;
      lines[Number(changed)].push("M" + at(radius,theta) + "Q" + at(radius+5,theta) + " " + at(tip,end));
    }
    $(id).replaceChildren(...lines.map(commands => {
      const path = document.createElementNS("http://www.w3.org/2000/svg","path");
      path.setAttribute("d",commands.join(""));
      return path;
    }));
  }
  $("bitCount").textContent = changes + " of 256 bits changed";
}

function drawTicket(doc) {
  $("origin").textContent = "Samjho · " + doc.mode;
  $("language").textContent = languages[doc.language];
  $("before").textContent = doc.before + "/5";
  $("after").textContent = doc.after + "/5";
  $("choice").textContent = choices[doc.decision];
  $("reviewStatus").textContent = reviewLabel(doc.review_needed);
  $("reviewStatus").dataset.needed = String(doc.review_needed);
  $("changeReview").hidden = doc.schema !== 2;
  $("sanctioned").textContent = money.format(doc.sanctioned);
  $("fee").textContent = "− " + money.format(doc.fee);
  $("insurance").textContent = "− " + money.format(doc.insurance);
  $("cash").textContent = money.format(doc.cash);
  $("weekly").textContent = money.format(doc.weekly) + " × " + doc.weeks + " weeks";
  $("total").textContent = money.format(doc.total);
  $("seal").textContent = doc.seal;
  // A decorative print of the seal. Each pair of digits determines one stroke.
  const strokes = doc.seal.match(/../g).map((pair, i) => {
    const height = 2 + parseInt(pair, 16) / 12;
    return "M" + (i * 5 + 2) + " " + (26 - height) + "v" + (height * 2);
  });
  $("sealWave").setAttribute("d", strokes.join(""));
}

let original = null;
let issuer = null;
let fromStage = false;

// Compare an unsigned report against the immutable weekly figure. No recall tolerance applies.
function compareWeekly(doc, input) {
  const raw = input.trim().replace(/^₹\s*/, "");
  const digits = raw.replaceAll(",", "");
  const amount = Number(digits);
  const total = amount * doc.weeks;
  if (!/^[1-9]\d{0,7}$/.test(digits) || !Number.isSafeInteger(total) ||
      (raw !== digits && "₹" + raw !== money.format(amount))) {
    return ["invalid", "Enter a positive amount in whole rupees.", "Use up to eight digits, for example 1095."];
  }
  const delta = amount - doc.weekly;
  const direction = delta > 0 ? "more" : "less";
  const weekly = money.format(Math.abs(delta));
  const difference = money.format(Math.abs(total - doc.total));
  const calculation = `${money.format(amount)} × ${doc.weeks} weeks = ${money.format(total)}`;
  if (!delta) return ["match", "Exact weekly match", calculation];
  return ["changed", `${weekly} ${direction} per week · ${difference} ${direction} in total`,
    `${calculation}. Changed terms need a fresh choice.`];
}

function comparePayment() {
  const input = $("reportedWeekly");
  const active = original && $("proof").dataset.state === "valid";
  const [status, headline, detail] = active && input.value
    ? compareWeekly(original.document, input.value) : ["", "", ""];
  input.setAttribute("aria-invalid", String(status === "invalid"));
  $("comparisonResult").dataset.result = status;
  $("difference").textContent = headline;
  $("projection").textContent = detail;
}

function clearComparison() {
  $("reportedWeekly").value = "";
  comparePayment();
}

$("reportedWeekly").oninput = comparePayment;
$("tryMore").onclick = () => {
  if (!original || $("proof").dataset.state !== "valid") return;
  $("reportedWeekly").value = String(original.document.weekly + 5);
  comparePayment();
};
window.addEventListener("pagehide", clearComparison);

function state(name, title, description, label = "", hint = "") {
  const valid = name === "valid";
  const busy = name === "checking" || name === "reading";
  $("proof").dataset.state = name;
  clearComparison();
  $("comparison").hidden = !valid;
  $("signedPayment").textContent = valid
    ? "Signed " + money.format(original.document.weekly) + " × " + original.document.weeks + " weeks" : "";
  $("tryMore").hidden = !valid || original.document.weekly + 5 > MAX_FIGURE;
  $("impressions").hidden = true;
  $("ticket").hidden = !valid;
  $("placeholder").hidden = valid;
  $("checkTitle").textContent = title;
  $("explanation").textContent = description;
  $("placeholderTitle").textContent = label;
  $("hint").textContent = hint;
  $("verifiedActions").hidden = $("experiment").hidden = !valid;
  $("restore").hidden = name !== "edited";
  $("retry").hidden = name !== "unavailable" || !original;
  $("offlineCopy").hidden = name !== "unavailable" || !fromStage || !original;
  $("cliFile").textContent = $("offlineCopy").hidden ? "samjho-receipt.json" : "samjho-unchecked.json";
  $("choose").disabled = busy;
  $("choose").classList.toggle("primary", name === "empty" || name === "bad");
  $("saveKey").hidden = !issuer || busy;
  $("keyInfo").textContent = !issuer ? keyHelp : issuer.mode === "temporary"
    ? "The temporary key changes when the server restarts. Offline checks need the public key from the time of issue."
    : "This server uses a configured signing key. Save its public key separately for future checks.";
}

function checking() {
  state("checking", "Checking signature…", "Using the public key from this server.",
    "Checking on this device", "The receipt stays in this browser.");
}

function badFile(description) {
  original = issuer = null;
  state("bad", "Cannot read receipt", description, "Summary hidden",
    "Choose a signed receipt JSON file or return to the stage for a new example.");
}

async function check({edit = "", focus = ""} = {}) {
  if (!original || $("proof").dataset.state === "checking") return;
  const doc = original.document;
  // The demo reuses the original key and signature. Only a disposable copy changes.
  const review = edit === "review_needed";
  const changed = review ? !doc.review_needed : doc.decision === "given" ? "declined" : "given";
  const copy = edit ? {...original, document:{...doc, [edit]:changed}} : original;
  checking();
  if (!issuer) {
    try {
      issuer = await serverKey();
    } catch {
      state("unavailable", "Key unavailable", "The server could not provide its public key. Retry when the server is ready.",
        "Summary hidden", "You can still check the file offline with a previously saved public key.");
      return;
    }
  }
  let verified;
  try {
    verified = await verifySignature(copy, issuer);
  } catch {
    state("unavailable", "Check unavailable", "Use a browser with Ed25519 support on HTTPS or localhost.",
      "Summary hidden", "Save the public key and use the offline verifier if you have the receipt file.");
    return;
  }
  if (edit && !verified) {
    const from = review ? reviewLabel(doc.review_needed) : choices[doc.decision];
    const to = review ? reviewLabel(changed) : choices[changed];
    const drawn = await drawChange(original,copy).then(() => true, () => false);
    state("edited", "Change detected", "The edited copy failed the signature check. Your original receipt is unchanged.",
      "Test copy only", "The copy changed “" + from + "” to “" + to + "”.");
    $("impressions").hidden = !drawn;
    $("restore").dataset.returnTo = review ? "changeReview" : "change";
    $("restore").focus();
  } else if (edit || !verified) {
    state("bad", "Signature mismatch", "This receipt could not be verified with the server’s current public key.",
      "Summary hidden", "Check the original file. If the key changed, use the saved public key offline.");
  } else {
    drawTicket(doc);
    state("valid", "Signature verified", doc.schema === 2
      ? "This server signed the figures, decision and review status at close. Reasons stay private. Later reviews are outside this receipt."
      : "This server signed the figures and decision. The older receipt has no review status.");
    if (focus) $(focus).focus();
  }
}

function openReceipt(text) {
  issuer = null;
  try {
    original = parseReceipt(text);
  } catch {
    badFile("This file does not match the signed receipt format. Full conversation records use a separate checker.");
    return;
  }
  return check();
}

function download(filename, text, type) {
  const url = URL.createObjectURL(new Blob([text], {type}));
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}

$("choose").onclick = () => $("receiptFile").click();
$("receiptFile").onchange = async event => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file || $("choose").disabled) return;
  if (file.size > MAX_BYTES) {
    badFile("This file exceeds 16 KB. Choose a smaller receipt.");
    return;
  }
  fromStage = false;
  issuer = original = null;
  state("reading", "Reading file…", "Checking the file format.", "Opening receipt", "Your file stays in this browser.");
  try {
    await openReceipt(await file.text());
  } catch {
    badFile("The browser cannot read this file. Check file permissions and choose it again.");
  }
  $("checkTitle").focus();
};
$("change").onclick = () => check({edit:"decision"});
$("changeReview").onclick = () => check({edit:"review_needed"});
$("restore").onclick = () => check({focus:$("restore").dataset.returnTo});
$("retry").onclick = () => {
  issuer = null;
  check();
};
$("printReceipt").onclick = () => {
  if ($("proof").dataset.state === "valid") window.print();
};
$("saveReceipt").onclick = () => {
  if ($("proof").dataset.state === "valid") {
    download("samjho-receipt.json", JSON.stringify(original, null, 2), "application/json");
  }
};
$("offlineCopy").onclick = () => {
  if (fromStage && original && $("proof").dataset.state === "unavailable") {
    download("samjho-unchecked.json", JSON.stringify(original, null, 2), "application/json");
  }
};
$("saveKey").onclick = () => {
  if (issuer) download("samjho-public-key.txt", issuer.key + "\n", "text/plain");
};

function theme(light) {
  document.documentElement.classList.toggle("light", light);
  $("theme").textContent = light ? "Dark mode" : "Light mode";
  try { sessionStorage.setItem("samjho_theme", light ? "light" : "dark"); } catch {}
}
$("theme").onclick = () => theme(!document.documentElement.classList.contains("light"));
document.addEventListener("keydown", event => {
  if (event.target === $("reportedWeekly")) return;
  if (event.key.toLowerCase() === "t" && !event.ctrlKey && !event.metaKey && !event.altKey && !event.repeat) {
    $("theme").click();
  }
});
try { theme(sessionStorage.getItem("samjho_theme") === "light"); } catch {}

if (location.hash === "#latest" || location.hash === "#story") {
  let text;
  const name = location.hash === "#story" ? "samjho_story_receipt" : "samjho_receipt";
  try { text = sessionStorage.getItem(name); } catch {}
  if (text) {
    fromStage = true;
    openReceipt(text);
  }
  else state("empty", "Receipt unavailable", "This tab has no saved receipt. Open a receipt file or finish another conversation.",
    "No receipt selected", "The stage and receipt page need the same tab with session storage enabled.");
}
