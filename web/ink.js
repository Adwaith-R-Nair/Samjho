// Decorative contours, independent of the microphone, receipt and review data.
(() => {
  const ns = "http://www.w3.org/2000/svg";
  function node(tag, attrs) {
    const element = document.createElementNS(ns, tag);
    for (const [name, value] of Object.entries(attrs)) element.setAttribute(name, value);
    return element;
  }

  // Open whorls echo the live fingerprint on the conversation screen.
  function whorl(i) {
    const r = 3 + i * 2.58;
    const start = 1.8 + .5 * Math.cos(i * 1.3);
    let path = "";
    for (let j = 0; j <= 64; j++) {
      const angle = start + (2 * Math.PI - .13 - .24 * (i % 4)) * j / 64;
      const y = r * 1.25 * Math.sin(angle);
      const x = r * Math.cos(angle) - 4 * Math.sin(y * .09 + i * .1);
      path += (j ? "L" : "M") + (50 + x).toFixed(1) + " " + (53 + y).toFixed(1);
    }
    return path;
  }

  function ribbon(i) {
    const t = i / 14;
    return `M0 45 C52 ${45-12*t} 54 ${12+75*t} 102 ${44-9*t}
      S159 ${83-96*t} 216 ${39+18*t}
      S256 ${25+39*t} 320 45`;
  }

  document.querySelectorAll("svg.ink").forEach((svg, index) => {
    const thumb = svg.classList.contains("whorl");
    const gradient = node("linearGradient", {id:"contour-" + index, x2:"100%", y2:thumb ? "94%" : "0%"});
    for (const [offset, tone] of [["0%", "cyan"], ["43%", "violet"], ["100%", "rose"]]) {
      gradient.append(node("stop", {offset, "stop-color":`var(--${tone})`}));
    }
    const defs = node("defs", {});
    defs.append(gradient);
    svg.append(defs);
    const group = node("g", {stroke:`url(#${gradient.id})`, "stroke-width":thumb ? 1.6 : 1.15});
    for (let i = 0; i < 15; i++) {
      group.append(node("path", {
        d:thumb ? whorl(i) : ribbon(i), pathLength:100, opacity:.96 - i * .032,
      }));
    }
    svg.append(group);
  });
})();
