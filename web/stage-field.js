// The classic shader, confined to the idle illustration. No audio or session data.
(() => {
  "use strict";
  const canvas = document.getElementById("stageField");
  const still = document.getElementById("stillField");
  const host = canvas.parentElement;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");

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
  if (!window.VoiceField || motion.matches || !window.ResizeObserver) return;

  class StageField extends window.VoiceField {
    resize() {
      const w = this.canvas.clientWidth, h = this.canvas.clientHeight;
      if (!this.gl || !w || !h) return;
      // VoiceField addresses its viewport in window coordinates. Keep the ridge
      // count in local units and zoom the artwork into the smaller drawing area.
      this.ratio = innerWidth / w;
      const scale = Math.min(w / 3.25, h / 3.5);
      Object.assign(this.u, {scale, zoom:this.ratio, cx:innerWidth * .55, cy:h * this.ratio * .5});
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
      super.frame(now);
      if (this.ready) host.classList.add("ready");
    }
  }

  const field = new StageField(canvas);
  if (!field.ok) return;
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
  host.parentElement.addEventListener("pointermove", e => {
    const box = canvas.getBoundingClientRect();
    field.setPointer((e.clientX - box.left) * field.ratio, (e.clientY - box.top) * field.ratio, true);
  });
  host.parentElement.addEventListener("pointerleave", () => field.setPointer(0, 0, false));
  sync();
})();
