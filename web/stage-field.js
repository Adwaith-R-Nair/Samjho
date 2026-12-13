// One Classic print moves with the conversation. voice.js attaches the existing
// analyser nodes during a mic session. This view never asks for microphone access.
const stageInk = (() => {
  "use strict";
  const canvas = document.getElementById("stageField");
  const still = document.getElementById("stillField");
  const host = canvas.parentElement;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const art = document.getElementById("voiceArt");
  const yellow = [1,.79,.045];
  const rgb = {red:[1,.095,.12], amber:yellow, almost:yellow, unclear:yellow, green:[.065,.96,.43]};
  const radii = [.22, .40, .58, .76, .94];

  // Trace one continuous spiral, splitting the path at the boundaries of the
  // same five bands as the shader. This also works when WebGL never starts.
  const bands = [];
  let path, previousPoint;
  for (let i = 0; i <= 2160; i++) {
    const a = i * Math.PI / 48;
    const radius = 2 + i / 20;
    const tilt = Math.min(1, radius / 34);
    const x = radius * Math.cos(a) + tilt * 8 * Math.sin(a * 2 - radius * .04) + 4 * Math.sin(radius * .09);
    const y = radius * 1.16 * Math.sin(a) + tilt * 6 * Math.cos(3 * a + radius * .04);
    const point = x.toFixed(1) + " " + y.toFixed(1);
    const band = radii.findIndex(r => Math.abs(r - radius / 79) <= .075);
    if (!path || band !== path.band) {
      path = {band, d:"M" + (previousPoint || point)};
      bands.push(path);
    }
    path.d += "L" + point;
    previousPoint = point;
  }
  const checks = [];
  for (const {band,d} of bands) {
    const segment = document.createElementNS(still.namespaceURI, "path");
    segment.setAttribute("d", d);
    if (band >= 0) checks[band] = segment;
    still.append(segment);
  }
  function drawStill(states, initial, active) {
    checks.forEach((segment, i) => {
      segment.dataset.check = active < 0 ? "grey" : states[i];
    });
  }
  if (!window.VoiceField || !window.ResizeObserver) return drawStill;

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

  StageField.RING_R = radii;
  const field = new StageField(canvas);
  if (!field.ok) return drawStill;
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
    drawStill(states, initial, active);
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
        const strength = active >= 0 && rgb[grade] ? 1.16 : 0;
        Object.assign(field.facts[i], {r,g,b,a:strength});
        Object.assign(field.first[i], {r:fr,g:fg,b:fb,a:strength && rgb[initial[i]] ? 1 : 0});
      });
      previous = states;
    });
  };
})();
