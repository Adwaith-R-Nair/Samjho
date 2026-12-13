// Local decorative contours. Live practice uses only the gated analysers in voice.js.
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

  const host = document.querySelector(".liveInk");
  if (!host) return;
  const canvas = host.querySelector("canvas");
  const motion = matchMedia("(prefers-reduced-motion: reduce), (forced-colors: active)");
  const colors = {pass:[.05,.89,.19], warn:[1,.48,.04], bad:[1,.1,.12], neutral:[.66,.48,1]};
  // These colours indicate practice feedback only. Saying no to a loan is neutral.
  const outcomes = {
    correct:"pass", complete:"pass", matched:"pass",
    retry:"warn", clarify:"warn", boundary:"warn", revisit:"warn", review:"warn", unknown:"warn",
    safety:"bad", private:"bad", crash:"bad",
  };
  let field;
  function feedback(result) {
    const tone = outcomes[result] || "neutral";
    document.body.dataset.ink = tone;
    if (!field) return;
    const rgb = colors[tone];
    field.u.rings = tone === "neutral" ? 0 : 1;
    for (const ring of field.facts) Object.assign(ring,{r:rgb[0],g:rgb[1],b:rgb[2],a:.87});
    field.ripple(0,rgb);
  }
  // Keep a vector print while the local shader is loading or unavailable.
  const ink = window.samjhoField = {
    analysers:{},
    feedback,
    attach(pair) {
      this.analysers = pair || {};
      field?.attach(pair);
    },
  };
  if (!window.VoiceField || !window.ResizeObserver || motion.matches) return;

  class PracticeField extends window.VoiceField {
    resize() {
      const w = canvas.clientWidth, h = canvas.clientHeight;
      if (!this.gl || !w || !h) return;
      // VoiceField addresses a full viewport. Map it to this one small canvas.
      this.ratio = innerWidth / w;
      Object.assign(this.u, {cx:innerWidth/2,cy:h*this.ratio/2,scale:w*.3,zoom:this.ratio});
      const size = Math.min(320, Math.round(w * 2));
      if (canvas.width !== size || canvas.height !== size) {
        canvas.width = canvas.height = size;
        this.gl.viewport(0,0,size,size);
      }
    }
    frame(now) {
      if (now - (this.painted || 0) < 33) return;
      this.painted = now;
      const t = (now-this.t0)/1000;
      this.u.travel = t*.18;
      this.u.rot = -.34 + .17*Math.sin(t*.62);
      this.u.unwind = .08 + Math.min(.29,(this.level.her + this.level.samjho)*.65);
      super.frame(now);
      if (this.ready) host.classList.add("lit");
    }
  }
  field = new PracticeField(canvas);
  if (!field.ok) return;
  Object.assign(field.u,{intro:1,depth:.2});
  new ResizeObserver(()=>field.resize()).observe(host);
  canvas.addEventListener("webglcontextlost",()=>host.classList.remove("lit"));
  motion.addEventListener("change",()=>{
    field.reduced = motion.matches;
    host.classList.remove("lit");
    field.start();
  });
  host.addEventListener("pointermove",e=>{
    const box=canvas.getBoundingClientRect();
    field.setPointer((e.clientX-box.left)*field.ratio,(e.clientY-box.top)*field.ratio,true);
  });
  host.addEventListener("pointerleave",()=>field.setPointer(0,0,false));
  host.addEventListener("pointerdown",e=>{
    const box=canvas.getBoundingClientRect();
    field.tap((e.clientX-box.left)*field.ratio,(e.clientY-box.top)*field.ratio);
  });
  field.start();
})();
