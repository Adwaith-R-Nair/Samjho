// One Classic print moves with the conversation. voice.js attaches the existing
// analyser nodes during a mic session. This view never asks for microphone access.
const stageInk = (() => {
  "use strict";
  const canvas = document.getElementById("stageField");
  const still = document.getElementById("stillField");
  const host = canvas.parentElement;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const art = document.getElementById("voiceArt");
  const yellow = [1,.73,.075];
  const rgb = {red:[1,.235,.21], amber:yellow, almost:yellow, unclear:yellow, green:[.12,.98,.53]};
  const radii = window.VoiceField?.RING_R || [.30, .44, .58, .72, .86];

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
    const band = radii.findIndex(r => Math.abs(r - radius / 84) <= .055);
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

  // The original conversation print uses a stationary spiral. Voice energy
  // moves the ridges. Each new fact draws its leader, lights and then settles.
  const leaders = document.createElementNS(still.namespaceURI, "svg");
  leaders.id = "printLeaders";
  host.append(leaders);
  const pins = radii.map((_, i) => {
    const make = name => document.createElementNS(still.namespaceURI, name);
    const group = make("g"), line = make("path"), dot = make("circle"), number = make("text");
    line.setAttribute("pathLength", "1");
    dot.setAttribute("r", "2.3");
    number.textContent = String(i + 1);
    group.append(line, dot, number);
    leaders.append(group);
    return {group, line, dot, number};
  });

  function positionPins(field, w, h) {
    leaders.setAttribute("viewBox", `0 0 ${w} ${h}`);
    pins.forEach(({line, dot, number}, i) => {
      const spread = field.u.scale < 90 ? .2 : .1;
      const p = field.ringPoint(i, Math.PI + (2 - i) * spread);
      const x = p.x.toFixed(1), y = p.y.toFixed(1);
      line.setAttribute("d", `M0 ${h * (.2 + i * .15)} L${x} ${y}`);
      dot.setAttribute("cx", x);
      dot.setAttribute("cy", y);
      number.setAttribute("x", p.x - (field.u.scale < 90 ? 3 + i * 3 : 7));
      number.setAttribute("y", p.y - 6);
    });
  }

  const beats = new Map();
  class StageField extends window.VoiceField {
    resize() {
      const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
      if (!this.gl || !w || !h) return;
      this.live = host.parentElement === art;
      // Keep the same fine lines as the full-screen print within a smaller panel.
      // Local coordinates also let each leader land exactly on its own ring.
      const scale = this.live ? Math.min(w / 2.65, h / 2.55) : Math.min(w / 3.25, h / 3.5);
      this.u.stageInk = this.live ? 1 : 0;
      this.ratio = this.live ? 1 : innerWidth / w;
      const zoom = this.ratio;
      Object.assign(this.u, {
        scale, zoom, cx:w * zoom * (this.live ? .5 : .55), cy:h * zoom * .5,
        viewportWidth:this.live ? w : innerWidth,
        cycles:this.live ? Math.max(14, Math.min(38, scale / 5.7)) : 0
      });
      if (this.live) positionPins(this, w, h);
      // Supersample this small panel, then let the renderer back off on a slow GPU.
      const dpr = this.live ? Math.min(2, Math.max(1.55, devicePixelRatio)) * this.q : this.dpr();
      const width = Math.round(w * dpr), height = Math.round(h * dpr);
      if (this.canvas.width !== width || this.canvas.height !== height) {
        this.canvas.width = width;
        this.canvas.height = height;
        this.gl.viewport(0, 0, width, height);
      }
      if (this.ready) this.render();
    }
    frame(now) {
      const t = (now - this.t0) / 1000;
      this.u.depth = this.live ? 0 : .28;
      this.u.travel = this.live ? 0 : .24 * t;
      this.u.unwind = this.live ? .3 : .28 + .04 * Math.sin(t * .85);
      this.u.rot = this.live ? 0 : .3 * Math.sin(t * .6);
      for (const [i, beat] of beats) {
        const age = (now - beat.start) / 1000;
        if (age < 0) continue;
        const pin = pins[i];
        if (!beat.lit) {
          this.ripple(i, beat.to);
          beat.lit = true;
          pin.group.classList.add("lit");
        }
        const u = 1 - Math.pow(1 - Math.min(1, age / .5), 3);
        const f = this.facts[i];
        f.r = beat.from.r + (beat.to[0] - beat.from.r) * u;
        f.g = beat.from.g + (beat.to[1] - beat.from.g) * u;
        f.b = beat.from.b + (beat.to[2] - beat.from.b) * u;
        f.a = 1 + 1.4 * Math.pow(2, -10 * age / 1.6);
        if (age >= 1.6) {
          f.a = 1;
          pin.group.classList.remove("lit");
          beats.delete(i);
        }
      }
      super.frame(now);
      if (this.ready && !motion.matches && !host.classList.contains("ready")) host.classList.add("ready");
    }
  }

  const field = new StageField(canvas);
  if (!field.ok) return drawStill;
  window.samjhoField = field;
  Object.assign(field.u, {intro:1, depth:.28});
  new ResizeObserver(() => field.resize()).observe(host);
  const sync = () => {
    field.reduced = motion.matches;
    if (motion.matches) {
      for (const [i, {to}] of beats) {
        Object.assign(field.facts[i], {r:to[0], g:to[1], b:to[2], a:1});
        pins[i].group.classList.remove("lit");
      }
      beats.clear();
      field.rip.on = 0;
    }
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

  // Coalesce the checks from a single reply. Text and the static print update
  // immediately. The animation never delays the next prompt or its audio.
  let previous = [];
  let pending;
  return (states, initial, active) => {
    drawStill(states, initial, active);
    cancelAnimationFrame(pending);
    pending = requestAnimationFrame(now => {
      if (field.live !== (host.parentElement === art)) field.resize();
      field.u.rings = active < 0 ? 0 : 1;
      if (active < 0) field.rip.on = 0;
      let order = 0;
      states.forEach((grade,i) => {
        const to = active >= 0 && rgb[grade];
        const original = to && rgb[initial[i]];
        const f = field.facts[i];
        const pin = pins[i];
        if (!to || grade !== previous[i]) pin.group.setAttribute("class", to ? grade : "grey");
        const [r,g,b] = original || [0,0,0];
        Object.assign(field.first[i], {r,g,b,a:original ? 1 : 0});
        if (!to) {
          beats.delete(i);
          Object.assign(f, {r:.43,g:.41,b:.54,a:0});
        } else if (motion.matches || !field.ok) {
          beats.delete(i);
          Object.assign(f, {r:to[0],g:to[1],b:to[2],a:1});
        } else if (grade !== previous[i]) {
          beats.set(i, {from:{...f}, to, start:now + 155 * order++, lit:false});
        }
      });
      previous = active < 0 ? [] : states;
    });
  };
})();
