// The classic fingerprint shares the guide clip's clock. No microphone or audio graph.
(() => {
  if (!window.VoiceField) return;
  const canvas = document.getElementById("field");
  const still = document.getElementById("fieldFallback");
  const motion = document.getElementById("motion");
  const preference = matchMedia("(prefers-reduced-motion: reduce)");
  const stacked = matchMedia("(max-width:760px),(max-aspect-ratio:9/10)");
  const field = new VoiceField(canvas, {reduced:preference.matches, fallbackSvg:still});
  const audio = document.getElementById("clip");
  const ink = {green:[.38,.89,.64],amber:[1,.72,.3],red:[1,.48,.42],violet:[.64,.5,1]};
  let inside = false;
  let paused = false;
  document.body.classList.add("printed");

  function place() {
    const h = document.getElementById("art").clientHeight;
    const small = stacked.matches;
    Object.assign(field.u, {
      cx:innerWidth * (small ? .52 : .731),
      cy:small ? h * .44 : innerHeight * .48,
      scale:small ? Math.min(innerWidth * .31, h * .235) : Math.min(innerWidth * .165, innerHeight * .239),
      intro:1, unwind:.385,
    });
    if (inside) Object.assign(field.u, {
      cx:innerWidth * (small ? .25 : .77),
      cy:small ? h * .555 : innerHeight * .435,
      scale:small ? Math.min(innerWidth * .142, h * .205) : Math.min(innerWidth * .123, innerHeight * .176),
      unwind:.21, depth:.24,
    });
    else Object.assign(field.u,{depth:0,rings:0});
    field.still();
  }

  function sync() {
    field.reduced = preference.matches || paused;
    document.body.classList.toggle("frozen",paused);
    motion.hidden = preference.matches || (!field.ok && !inside);
    const label = {
      en:["Pause animation","Play animation"], hi:["गति रोकें","गति चलाएँ"], ml:["ചലനം നിർത്തുക","ചലനം തുടങ്ങുക"],
    }[document.documentElement.lang][Number(paused)];
    motion.setAttribute("aria-label", label);
    motion.title = label;
    motion.querySelector("use").setAttribute("href", paused ? "#triangle" : "#bars");
    place();
    field.start();
  }
  motion.onclick = () => { paused = !paused; sync(); };
  preference.addEventListener("change", sync);
  addEventListener("resize", place);
  document.addEventListener("storyprint", ({detail:{tone,count,current}}) => {
    inside = current > 0;
    const color = tone === "review" ? ink.green : ink[tone];
    field.u.rings = color && tone !== "violet" ? 1 : 0;
    field.rip.on = 0;
    if (color) {
      field.facts.forEach((f,i) => Object.assign(f,{r:color[0],g:color[1],b:color[2],a:i<count ? 1.15 : 0}));
      if (count && !field.reduced) field.ripple(count-1,tone === "review" ? ink.amber : color);
    }
    sync();
  });
  canvas.addEventListener("webglcontextlost", sync);
  canvas.addEventListener("webglcontextrestored", () => {
    canvas.hidden = !field.ok;
    still.toggleAttribute("hidden", field.ok);
    sync();
  });
  document.addEventListener("pointermove", e => {
    if (field.running && e.pointerType === "mouse") field.setPointer(e.clientX, e.clientY, true);
  });
  document.addEventListener("pointerleave", () => field.setPointer(-9999, -9999, false));
  document.addEventListener("pointerdown", e => {
    if (field.running) field.tap(e.clientX, e.clientY);
  });
  const play = document.getElementById("playStory");
  let last = scrollY;
  field.onFrame = () => {
    const target = inside ? .21 : play.matches(":hover, :focus-visible") ? .66 : .385;
    field.u.unwind += (target - field.u.unwind) * .055;
    field.velIn = (scrollY - last) * .55;
    last = scrollY;
    if (inside && !audio.paused && audio.storyPeaks && audio.duration) {
      const peaks = audio.storyPeaks;
      field.feed("samjho",(peaks[Math.floor(peaks.length * audio.currentTime / audio.duration)] || 0) * .56);
    }
  };
  sync();
})();
