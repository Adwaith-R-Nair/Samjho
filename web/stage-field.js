// One Classic print moves with the conversation. voice.js attaches the existing
// analyser nodes during a mic session. This view never asks for microphone access.
const stageInk = (() => {
  "use strict";
  const canvas = document.getElementById("stageField");
  const still = document.getElementById("stillField");
  const host = canvas.parentElement;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const art = document.getElementById("voiceArt");
  const rgb = {red:[1,.48,.42], amber:[1,.72,.3], unclear:[1,.72,.3], green:[.38,.89,.64]};

  // A static ink print remains visible during shader startup and without WebGL.
  const ridge = document.createElementNS(still.namespaceURI, "path");
  let d = "";
  for (let i = 0; i <= 2160; i++) {
    const a = i * Math.PI / 48;
    const radius = 2 + i / 20;
    const tilt = Math.min(1, radius / 34);
    const x = radius * Math.cos(a) + tilt * 8 * Math.sin(a * 2 - radius * .04) + 4 * Math.sin(radius * .09);
    const y = radius * 1.16 * Math.sin(a) + tilt * 6 * Math.cos(3 * a + radius * .04);
    d += (i ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1);
  }
  ridge.setAttribute("d", d);
  still.append(ridge);
  if (!window.VoiceField || !window.ResizeObserver) return;

  class StageField extends window.VoiceField {
    resize() {
      const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
      if (!this.gl || !w || !h) return;
      // VoiceField addresses its viewport in window coordinates. Keep the ridge
      // count in local units and zoom the artwork into the smaller drawing area.
      this.ratio = innerWidth / w;
      const live = host.parentElement === art;
      const scale = live ? Math.min(w / 2.8, h / 3.12) : Math.min(w / 3.25, h / 3.5);
      Object.assign(this.u, {scale, zoom:this.ratio, cx:innerWidth * (live ? .5 : .55), cy:h * this.ratio * .5});
      const width = Math.round(w * this.dpr()), height = Math.round(h * this.dpr());
      if (this.canvas.width !== width || this.canvas.height !== height) {
        this.canvas.width = width;
        this.canvas.height = height;
        this.gl.viewport(0, 0, width, height);
      }
      if (this.ready) this.render();
    }
    frame(now) {
      const t = (now - this.t0) / 1000;
      this.u.travel = .24 * t;
      this.u.unwind = .28 + .04 * Math.sin(t * .85);
      this.u.rot = .3 * Math.sin(t * .6);
      if (this.u.rings) this.u.unwind += Math.min(.17, this.level.samjho * .4);
      super.frame(now);
      if (this.ready) host.classList.add("ready");
    }
  }

  const field = new StageField(canvas);
  if (!field.ok) return;
  window.samjhoField = field;
  Object.assign(field.u, {intro:1, depth:.28});
  new ResizeObserver(() => field.resize()).observe(host);
  const sync = () => {
    field.reduced = motion.matches;
    host.classList.toggle("ready", !motion.matches && field.ok && field.ready);
    field.start();
  };
  motion.addEventListener("change", sync);
  canvas.addEventListener("webglcontextlost", () => host.classList.remove("ready"));
  canvas.addEventListener("webglcontextrestored", sync);
  const story = host.closest(".story");
  story.addEventListener("pointermove", e => {
    const box = canvas.getBoundingClientRect();
    field.setPointer((e.clientX - box.left) * field.ratio, (e.clientY - box.top) * field.ratio, true);
  });
  story.addEventListener("pointerleave", () => field.setPointer(0, 0, false));
  sync();

  // As in Classic the short arc preserves the original check after a correction.
  // Coalesce a full teach-back or a walkthrough rewind into one visual update.
  let previous = [];
  let pending;
  return (states, initial, active) => {
    cancelAnimationFrame(pending);
    pending = requestAnimationFrame(() => {
      field.u.rings = active < 0 ? 0 : 1;
      if (active < 0) field.rip.on = 0;
      const changed = states.findIndex((s,i) => rgb[s] && s !== previous[i]);
      const pulse = states[active] !== previous[active] ? active : changed;
      if (active >= 0 && pulse >= 0 && !motion.matches) field.ripple(pulse, rgb[states[pulse]]);
      states.forEach((grade,i) => {
        const [r,g,b] = rgb[grade] || [0,0,0];
        const [fr,fg,fb] = rgb[initial[i]] || [0,0,0];
        const strength = grade === "green" && states[active] !== "green" ? .42 : 1.12;
        Object.assign(field.facts[i], {r,g,b,a:rgb[grade] ? strength : 0});
        Object.assign(field.first[i], {r:fr,g:fg,b:fb,a:rgb[initial[i]] ? 1 : 0});
      });
      previous = states;
    });
  };
})();
