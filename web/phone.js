// Real phone call: a small form asks for an Indian mobile number and consent, POST /api/call places the call,
// and /ws/watch streams the call's UI events (the same ones text and browser voice emit) into this page.
// The session view shows a call card: its state (placing, ringing, connected, ended, not answered, failed), the
// masked number, that it shows as an International Call from a +1 (US) number, and a timer while connected.
// "End call" asks the server to hang up (POST /api/call/end with this call's watch id, which only this page holds);
// "Stop following" only closes this page's watch and leaves the call running.
(() => {
  const STATE = {
    placing: { label: "Placing the call", hint: "One moment." },
    ringing: { label: "Ringing", hint: "Pick up the call; this page follows it live." },
    connected: { label: "Connected", hint: "Speak on the phone. End it here, or hang up on the phone." },
    ended: { label: "Call ended", hint: "" },
    not_answered: { label: "Not answered", hint: "No one picked up. Press New session to try again." },
    failed: { label: "Could not follow the call", hint: "The call may still ring. Press New session to try again." },
    stopped: { label: "Not following", hint: "This page stopped following. The call goes on until the phone hangs up." },
  };
  // The status line stays short; the call card below it carries the number and the details.
  const STATUS = {
    placing: () => "Placing the call...",
    ringing: () => "Ringing.",
    connected: () => "Call connected. This panel follows the call live.",
    ended: () => "Call ended.",
    not_answered: () => "The call was not answered.",
    failed: () => "Could not follow the call.",
    stopped: () => "Stopped following the call.",
  };
  const PHONE_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4h3l2 5-2.5 1.5a11 11 0 0 0 6 6L15 14l5 2v3a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2Z"/></svg>';

  let box = null;
  let watch = null;
  let recordNote = false; // this call is being recorded for a demo replay
  let card = null;
  let number = "";
  let connectedAt = 0;
  let timer = 0;
  let watchId = ""; // this call's watch id: also the permission to end it

  // The access code arrives once in the shared link (?k=...) and is kept for this tab.
  const params = new URLSearchParams(location.search);
  try {
    if (params.get("k")) {
      sessionStorage.setItem("samjho_k", params.get("k"));
      history.replaceState(null, "", location.pathname + location.hash);
    }
  } catch (e) {
    /* storage blocked: the code is read from the URL each time */
  }
  function accessCode() {
    try {
      return sessionStorage.getItem("samjho_k") || params.get("k") || "";
    } catch (e) {
      return params.get("k") || "";
    }
  }

  // Same masking as the server (app/phone.py mask): +91XXXXXX3210.
  const mask = (n) => (n.length > 7 ? n.slice(0, 3) + "X".repeat(n.length - 7) + n.slice(-4) : "X".repeat(n.length));
  const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

  // The form is in the page (#phoneForm, start options); its errors show under it (#phoneErr).
  function form() {
    if (box) return box;
    box = document.getElementById("phoneForm");
    box.addEventListener("submit", (e) => {
      e.preventDefault();
      call().catch((err) => formNote(err.message, true));
    });
    // Live +91 check while typing: the field says what is wrong before the call is placed.
    box.phone.addEventListener("input", () => {
      const v = box.phone.value.replace(/[\s-]/g, "");
      const ok = /^\+91[6-9]\d{9}$/.test(v);
      box.phone.setAttribute("aria-invalid", String(v.length > 3 && !ok));
      if (ok) formNote("", false);
    });
    return box;
  }

  function formNote(text, isError) {
    const p = document.getElementById("phoneErr");
    p.textContent = text;
    p.hidden = !text;
    p.classList.toggle("is-note", !isError);
  }

  // ---------------------------------------------------------------- the call card (session view)
  function ensureCard() {
    if (card && card.isConnected) return card;
    card = document.createElement("div");
    card.className = "call-card";
    card.innerHTML = `
      <span class="cc-icon">${PHONE_SVG}</span>
      <div class="cc-main">
        <p class="cc-line"><b class="cc-state"></b> <span class="cc-num tnum"></span> <span class="cc-timer tnum" hidden>0:00</span></p>
        <p class="cc-note">It shows as an International Call from a +1 (US) number.</p>
        <p class="cc-hint"></p>
      </div>
      <button type="button" class="btn cc-end">End call</button>
      <button type="button" class="btn btn-quiet cc-stop">Stop following</button>`;
    card.querySelector(".cc-stop").onclick = () => {
      stop();
      setState("stopped");
    };
    card.querySelector(".cc-end").onclick = endCall;
    document.getElementById("sessionStatus").prepend(card);
    return card;
  }

  function setState(s, n) {
    const c = ensureCard();
    if (n) number = n;
    c.className = `call-card is-${s}`;
    c.querySelector(".cc-state").textContent = STATE[s].label;
    c.querySelector(".cc-num").textContent = number;
    c.querySelector(".cc-hint").textContent = STATE[s].hint;
    c.querySelector(".cc-hint").hidden = !STATE[s].hint;
    c.querySelector(".cc-stop").hidden = !(s === "placing" || s === "ringing" || s === "connected");
    c.querySelector(".cc-end").hidden = !((s === "ringing" || s === "connected") && watchId);
    const live = s === "placing" || s === "ringing" || s === "connected";
    document.getElementById("status").textContent = STATUS[s](number);
    document.getElementById("recNote").hidden = !(recordNote && live);
    if (s === "connected" && !connectedAt) {
      connectedAt = performance.now();
      clearInterval(timer);
      timer = setInterval(tick, 500);
      tick();
    }
    if (!live) clearInterval(timer);
  }

  function tick() {
    const t = card && card.querySelector(".cc-timer");
    if (!t || !connectedAt) return;
    t.hidden = false;
    t.textContent = clock((performance.now() - connectedAt) / 1000);
  }

  async function call() {
    const f = form();
    const phone = f.phone.value.replace(/[\s-]/g, "");
    if (!/^\+91[6-9]\d{9}$/.test(phone)) throw new Error("Enter an Indian mobile number as +91 followed by 10 digits.");
    if (!f.consent.checked) throw new Error("Please tick the box to agree to receive the demo call.");
    // Only with the consent box ticked: the person answering agrees to be recorded and shown as a demo replay.
    const record = Boolean(document.getElementById("recordConsent")?.checked);
    const button = f.querySelector("button");
    button.disabled = true;
    formNote("Placing the call...", false);
    try {
      const res = await fetch("/api/call", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ phone, consent: true, lang: window.samjhoLang(), k: accessCode(), record }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || res.statusText);
      window.samjhoShowSession("phone");
      window.samjhoReset();
      formNote("", false);
      recordNote = record;
      connectedAt = 0;
      watchId = data.watch_id;
      setState("placing", mask(phone));
      follow(data.watch_id);
    } finally {
      button.disabled = false;
    }
  }

  function follow(id) {
    if (watch) watch.close();
    const proto = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${location.host}/ws/watch?id=${encodeURIComponent(id)}`);
    watch = ws;
    ws.onmessage = (msg) => {
      const ev = JSON.parse(msg.data);
      if (ev.type === "call") {
        if (STATE[ev.status]) setState(ev.status, ev.to);
        else document.getElementById("status").textContent = ev.status;
        return;
      }
      if (ev.type === "case" && ev.case === "WATCH_UNKNOWN") setState("failed");
      window.samjhoHandleEvent(ev);
    };
    ws.onclose = () => {
      if (watch === ws) watch = null;
    };
  }

  // Leaving the session view: close the watch socket and the timer. The call itself is on the phone.
  function stop() {
    if (watch) {
      watch.onmessage = null;
      watch.close();
      watch = null;
    }
    clearInterval(timer);
    timer = 0;
  }

  // Hang up through the server. The watch then reports "ended"; if the server cannot reach Twilio, say so.
  async function endCall() {
    const btn = card && card.querySelector(".cc-end");
    if (!watchId || !btn) return;
    btn.disabled = true;
    try {
      const res = await fetch("/api/call/end", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ watch_id: watchId }),
      });
      if (!res.ok) throw new Error();
      watchId = "";
      setState("ended");
    } catch (e) {
      btn.disabled = false;
      card.querySelector(".cc-hint").textContent = "Could not end it from here; hang up on the phone.";
      card.querySelector(".cc-hint").hidden = false;
    }
  }

  function open() {
    form().hidden = false;
    form().querySelector("input[name=phone]").focus();
  }
  form();

  window.samjhoPhone = { open, stop };
})();
