"use strict";

// Treat a date as a calendar day everywhere, including across daylight saving changes.
function weeklySchedule(first, loan, budget) {
  if (!/^20\d\d-\d\d-\d\d$/.test(first)) return [];
  const date = new Date(first + "T00:00:00Z");
  if (!Number.isFinite(date.getTime()) || date.toISOString().slice(0,10) !== first) return [];
  const months = [];
  for (let i = 0; i < loan.instalments; i++) {
    if (i === 0 || date.getUTCDate() <= 7) {
      const name = date.toLocaleDateString("en-IN", {month:"long", year:"numeric", timeZone:"UTC"});
      months.push({name, days:[], cost:0});
    }
    const month = months[months.length - 1];
    month.days.push(date.getUTCDate());
    month.cost += loan.instalment;
    month.balance = budget - month.cost;
    if (month.balance < 0 && !month.firstShort) month.firstShort = date.getUTCDate();
    date.setUTCDate(date.getUTCDate() + 7);
  }
  return months;
}

if (typeof module !== "undefined") module.exports = {weeklySchedule};

function openCalendar(loan, sample, practiceBudget) {
  const dialog = $("calendar"), first = $("firstDue"), funds = $("monthlyFunds");
  const earlier = $("earlier"), later = $("later");
  let index = 0, months = [];
  const balanceLabel = n => n === 0 ? "Exact fit" : amount(Math.abs(n)) + (n < 0 ? " short" : " left");

  function monthView(month, weekday) {
    const {name, days, cost, balance, firstShort} = month;
    const view = el("section","","calendarMonth");
    const strip = el("div","","dueStrip");
    for (const day of days) {
      const tile = el("span","","dueDay");
      tile.append(el("small",weekday + " "),el("b",day + " "));
      if (firstShort && day >= firstShort) tile.classList.add("uncovered");
      strip.append(tile);
    }
    const total = el("div","","dueTotal");
    total.append(el("strong",balanceLabel(balance),balance < 0 ? "red" : "valid"));
    if (firstShort) total.append(el("span","Gap starts " + firstShort + " " + name.slice(0,3),"small"));
    view.append(el("h3",name),strip,el("div",days.length + " × " + amount(loan.instalment) + " = " + amount(cost),"small"),total);
    return view;
  }

  function render() {
    const weekday = new Date(first.value + "T00:00:00Z").toLocaleDateString("en-IN", {weekday:"short",timeZone:"UTC"});
    const pair = months.slice(index,index + 2);
    $("datePair").replaceChildren(...pair.map(m => monthView(m,weekday)));
    $("monthRange").textContent = (index + 1) + " & " + (index + 2) + " of " + months.length;
    earlier.setAttribute("aria-disabled",String(index === 0));
    later.setAttribute("aria-disabled",String(index === months.length - 2));
    Array.from($("dueTrack").children).forEach((button,i) => {
      const visible = i === index || i === index + 1;
      button.classList.toggle("current",visible);
      button.setAttribute("aria-label",(visible ? "Showing " : "Show ") + button.title);
    });
  }

  function drawTerm() {
    const count = months.filter(m => m.balance < 0).length;
    $("shortCount").textContent = "Short in " + count + " of " + months.length + " months";
    const track = months.map((m,i) => {
      const button = el("button",m.name.slice(0,3));
      const bar = el("span","");
      bar.style.setProperty("--dues",m.days.length);
      button.prepend(bar);
      button.classList.toggle("short",m.balance < 0);
      button.title = m.name + " · " + m.days.length + " due · " + balanceLabel(m.balance);
      button.onclick = () => { index = Math.min(i,months.length - 2); render(); };
      return button;
    });
    $("dueTrack").replaceChildren(...track);
  }

  function calculate() {
    const budget = Number(funds.value);
    funds.setAttribute("aria-valuetext",budget + " rupees");
    $("monthlyValue").textContent = amount(budget);
    months = weeklySchedule(first.value, loan, budget);
    first.setAttribute("aria-invalid",String(!months.length));
    show("dateError",!months.length);
    show("calendarResult",Boolean(months.length));
    if (months.length) {
      drawTerm();
      render();
    }
  }

  earlier.onclick = () => { if (index > 0) { index--; render(); } };
  later.onclick = () => { if (index + 2 < months.length) { index++; render(); } };
  first.oninput = () => { index = 0; calculate(); };
  funds.oninput = calculate;
  first.value = sample === "A" ? "2027-02-01" : "2027-03-01";
  funds.value = practiceBudget ?? (sample === "A" ? 4500 : 3000);
  $("calendarLoan").textContent = "Sample " + sample + " · " + amount(loan.instalment) + " × " + loan.instalments + " weeks";
  calculate();
  dialog.showModal();
  dialog.scrollTop = 0;
}
