// Shared helpers for the local stage and review screens.
const $ = id => document.getElementById(id);
const labels = {cash_in_hand: "Cash in hand", deductions: "Deductions", instalment: "Instalment",
  frequency: "How often", total: "Total repaid"};
const decisions = {given: "Yes", declined: "No", deferred: "Later", later: "Later", stopped: "Stopped",
  not_given: "No clear consent", incomplete: "Incomplete", not_started: "Not started"};
const caseNames = {CALLBACK: "Callback", HOLD_REVIEW: "Grievance officer only", AFFORDABILITY_REVIEW: "Affordability review"};

function el(tag, text, cls = "") {
  const node = document.createElement(tag);
  node.className = cls;
  node.textContent = text;
  return node;
}

function show(id, visible = true) { $(id).hidden = !visible; }
function notice(message = "") { $("error").textContent = message; show("error", Boolean(message)); }

async function api(path, body, headers = {}) {
  const options = {headers, cache: "no-store"};
  if (body !== undefined) {
    options.method = "POST";
    options.body = JSON.stringify(body);
    headers["Content-Type"] = "application/json";
  }
  const response = await fetch(path, options);
  const data = await response.json().catch(() => null);
  if (!response.ok || !data) {
    const message = typeof data?.detail === "string" ? data.detail : "Cannot reach Samjho. Please retry.";
    throw Object.assign(new Error(message), {status: response.status});
  }
  return data;
}

function stored(key, value) {
  try {
    if (value !== undefined) sessionStorage.setItem(key, value);
    return sessionStorage.getItem(key) || "";
  } catch { return ""; }
}
let access = new URLSearchParams(location.search).get("k") || stored("samjho_k");
if (location.search.includes("k=")) {
  stored("samjho_k", access);
  history.replaceState(null, "", location.pathname + location.hash);
}
function setTheme(light) {
  document.documentElement.classList.toggle("light", light);
  $("theme").textContent = light ? "Dark mode" : "Light mode";
  stored("samjho_theme", light ? "light" : "dark");
}
setTheme(stored("samjho_theme") === "light");
$("theme").onclick = () => setTheme(!document.documentElement.classList.contains("light"));
document.addEventListener("keydown", e => {
  if (e.key.toLowerCase() === "t" && !e.ctrlKey && !e.metaKey && !e.altKey &&
      !e.target.matches("input, textarea, select")) $("theme").click();
});
