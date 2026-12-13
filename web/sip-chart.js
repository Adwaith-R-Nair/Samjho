// Display the two illustrative paths supplied by the server. No market feed or forecast.
(() => {
  const t = text => window.sipUI?.t(text) ?? text;
  const months = 12, initial = 6;
  const money = n => "₹" + n.toLocaleString("en-IN");
  const units = n => n.toLocaleString("en-IN", {maximumFractionDigits:2});
  const names = {dip:"Dip", rally:"Rally"};
  const previous = new WeakMap();

  function element(tag, cls, text="") {
    const item = document.createElement(tag);
    item.className = cls;
    item.textContent = text;
    return item;
  }

  function svg(tag, attrs) {
    const item = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, value] of Object.entries(attrs)) item.setAttribute(key, value);
    return item;
  }

  function drawSipChart(container, model, reset=false) {
    const state = (!reset && previous.get(container)) || {month:initial, mode:"price"};
    previous.set(container, state);
    const chart = element("div", "sipChart");
    const head = element("div", "sipChartHead");
    const legend = element("div", "sipLegend");
    const modes = element("div", "sipModes");
    const frame = element("div", "sipFrame");
    const plot = element("div", "sipPlot");
    const axis = element("div", "sipAxis");
    const cursor = element("div", "sipCursor");
    const readout = element("div", "sipReadout");
    const label = element("strong", "sipPeriod");
    const details = element("div", "sipDetails");
    const paths = model.paths;
    for (const path of paths) legend.append(element("span", path.id, names[path.id]));
    for (const [mode, text] of [["price",t("Unit price")], ["value",t("Value")]]) {
      const button = element("button", "", text);
      button.type = "button";
      button.dataset.mode = mode;
      button.onclick = () => { state.mode = mode; render(); };
      modes.append(button);
    }
    head.append(legend, element("span", "sipHint", t("Tap or drag to inspect a month")), modes);
    frame.tabIndex = 0;
    frame.setAttribute("role", "slider");
    frame.setAttribute("aria-valuemin", "1");
    frame.setAttribute("aria-valuemax", String(months + 1));
    frame.setAttribute("aria-description", t("Use arrow keys to explore months. End shows the value after the final purchase."));
    frame.append(plot, axis);
    readout.append(label, details);
    chart.append(head, frame, readout);
    container.replaceChildren(chart);

    const x = index => index / months * 100;
    const range = () => {
      if (state.mode === "price") return [70, 85, 100, 115, 130];
      const max = Math.max(...paths.flatMap(path => [...path.values, path.value]));
      const step = 10 ** Math.max(0, Math.floor(Math.log10(max || 1)) - 1);
      const tick = Math.max(step, Math.ceil(max / (4 * step)) * step);
      return [0, tick, 2*tick, 3*tick, 4*tick];
    };
    const points = path => state.mode === "price" ? [...path.nav, path.end_nav] : [...path.values, path.value];
    let y;

    function inspect(index) {
      const atEnd = index === months;
      state.month = index;
      cursor.style.left = x(index) + "%";
      axis.querySelectorAll(".sipMonth").forEach((tick, i) => tick.classList.toggle("current", i === index));
      cursor.replaceChildren();
      details.replaceChildren();
      const holdings = atEnd || state.mode === "value";
      const period = atEnd ? t("End") : `${t("Month")} ${index+1}`;
      label.textContent = `${period} · ${t(holdings ? "units held" : "units bought")}`;
      const announcement = [label.textContent];
      for (const path of paths) {
        const point = element("i", path.id);
        point.style.top = y(points(path)[index]) + "%";
        cursor.append(point);
        const quantity = units(holdings ? path.holdings[atEnd ? months-1 : index] : path.units[index]);
        const price = money(atEnd ? path.end_nav : path.nav[index]);
        const value = money(atEnd ? path.value : path.values[index]);
        const text = state.mode === "price" ? `${quantity} × ${price}` : `${value} · ${quantity} ${t("units")}`;
        const line = element("span", path.id);
        line.append(element("b", "", names[path.id]), document.createTextNode(text));
        details.append(line);
        announcement.push(`${names[path.id]}, ${text}`);
      }
      frame.setAttribute("aria-valuenow", String(index + 1));
      frame.setAttribute("aria-valuetext", announcement.join(". "));
    }

    function render() {
      const ticks = range();
      y = value => 100 * (ticks.at(-1) - value) / (ticks.at(-1) - ticks[0]);
      for (const button of modes.children) button.setAttribute("aria-pressed", String(state.mode === button.dataset.mode));
      frame.setAttribute("aria-label", state.mode === "price" ? t("Unit price by month") : t("Account value by month"));
      frame.style.setProperty("--y-width", (money(ticks.at(-1)).length + 1) + "ch");
      plot.replaceChildren();
      axis.replaceChildren();
      for (const tick of ticks) {
        const grid = element("div", "sipTick");
        grid.style.top = y(tick) + "%";
        grid.append(element("span", "", money(tick)));
        axis.append(grid);
      }
      for (let i=0; i<=months; i++) {
        const text = element("span", "sipMonth", i === months ? (document.documentElement.lang === "ml" ? "◆" : t("End")) : String(i+1));
        text.style.left = x(i) + "%";
        if (i % 3) text.classList.add("minor");
        axis.append(text);
      }
      for (const path of paths) {
        const graph = svg("svg", {viewBox:"0 0 600 100", preserveAspectRatio:"none", class:path.id});
        const series = points(path).map((v,i) => [6*x(i), y(v)].join(","));
        const line = series.slice(0, months).join(" ");
        if (state.mode === "price") {
          // Purchases 1 and 12 have the same unit price. Shade their intervening changes.
          graph.append(svg("polygon", {points:line}));
        }
        graph.append(svg("polyline", {points:line}));
        graph.append(svg("polyline", {points:series.slice(-2).join(" "), class:"closing"}));
        plot.append(graph);
        for (let i=0; i<=months; i++) {
          const mark = element("i", path.id);
          mark.style.left = x(i) + "%";
          mark.style.top = y(points(path)[i]) + "%";
          plot.append(mark);
        }
      }
      plot.append(cursor);
      inspect(state.month);
    }

    function select(event) {
      const bounds = plot.getBoundingClientRect();
      const month = Math.round(months * (event.clientX - bounds.left) / bounds.width);
      if (Number.isFinite(month) && month !== state.month) inspect(Math.max(0, Math.min(months, month)));
    }
    frame.onpointerdown = event => {
      if (!event.isPrimary) return;
      frame.setPointerCapture(event.pointerId);
      select(event);
    };
    frame.onpointermove = event => { if (event.isPrimary) select(event); };
    frame.onkeydown = event => {
      const now = state.month;
      const target = {ArrowLeft:now-1, ArrowDown:now-1, ArrowRight:now+1, ArrowUp:now+1,
                      Home:0, End:months, PageUp:now+3, PageDown:now-3}[event.key];
      if (target === undefined) return;
      event.preventDefault();
      inspect(Math.max(0, Math.min(months, target)));
    };
    render();
  }

  window.drawSipChart = drawSipChart;
})();
