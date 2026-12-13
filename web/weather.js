// Draw only while a guide clip plays. Use its clock for seeking, pauses and speed changes.
(() => {
  const layer = document.getElementById("weather");
  const player = document.getElementById("clip");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  const ctx = layer.getContext("2d");
  if (!ctx) return;

  // Stable positions make the same passage look the same on rewind.
  const wrap = n => n - Math.floor(n);
  const particles = Array.from({length:170}, (_,i) => ({
    x:wrap(i * .754877666), y:wrap(i * .569840291), depth:wrap(i * .381966011),
  }));
  let frame, previous;
  function draw() {
    if (player.paused || document.hidden || motion.matches) return;
    frame = requestAnimationFrame(draw);
    const t = player.currentTime;
    if (Math.abs(t - previous) < .033) return;
    previous = t;
    const w = layer.clientWidth, h = layer.clientHeight;
    if (layer.width !== w || layer.height !== h) {
      layer.width = w;
      layer.height = h;
    }
    ctx.clearRect(0,0,w,h);
    const rain = document.querySelector("#art img.visible")?.dataset.still === "rain";
    for (const {x,y,depth:d} of particles) {
      if (rain) {
        // Parallel streaks in a crosswind, closer drops travel farther across the frame.
        const speed = .64 + .92 * d;
        const u = wrap(x - t * speed * .39) * (w + 18);
        const v = wrap(y + t * speed) * (h + 36) - 32;
        const length = 6 + 25 * d;
        ctx.strokeStyle = "rgba(220,251,246," + (.08 + d * .18) + ")";
        ctx.lineWidth = .5 + d;
        ctx.beginPath();
        ctx.moveTo(u,v);
        ctx.lineTo(u-length*.39, v+length);
        ctx.stroke();
      } else if (d > .66) {
        const light = .5 + .5 * Math.sin(6*x + t*(.6 + y));
        ctx.fillStyle = "rgba(255,223,146," + light * .65 + ")";
        ctx.beginPath();
        ctx.arc(w*x + 14*Math.sin(t*.65 + y*14), wrap(y-t*.025*d)*h, d*1.65, 0, 2*Math.PI);
        ctx.fill();
      }
    }
  }
  function sync() {
    cancelAnimationFrame(frame);
    layer.hidden = motion.matches || document.hidden || !player.hasAttribute("src") || player.ended;
    if (!layer.hidden && !player.paused) {
      previous = -1;
      draw();
    }
  }
  for (const event of ["playing","pause","ended"]) player.addEventListener(event,sync);
  player.addEventListener("emptied", () => {
    cancelAnimationFrame(frame);
    layer.hidden = true;
    ctx.clearRect(0,0,layer.width,layer.height);
  });
  document.addEventListener("visibilitychange",sync);
  motion.addEventListener("change",sync);
})();
