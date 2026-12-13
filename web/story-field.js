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
  let inside = document.body.classList.contains("inside");
  let paused = false;
  document.body.classList.add("printed");

  // The story changes chapter halfway down the cover. Keep the print on its own
  // continuous path so loading text, switching languages or reversing won't snap it.
  const art = document.getElementById("art");
  const cash = document.getElementById("cash");
  const chapterArt = art.querySelector("img");
  const cover = document.getElementById("cover");
  const settleMs = 125;
  const mix = (a,b,t) => a + (b-a)*t;
  let start, end, distance, progress, target, previous, pending;
  let blend = 0, rings = false;

  function draw() {
    // Ease both ends. Keep the same ridges as the print crosses the renderer's
    // usual size breakpoints instead of adding or dropping a band mid-scroll.
    blend = progress * progress * (3 - 2 * progress);
    const x = mix(start.x, end.x, blend);
    const y = mix(start.y, end.y, blend);
    const scale = mix(start.scale, end.scale, blend);
    art.style.setProperty("--journey", blend.toFixed(5));
    art.style.setProperty("--print-x", x + "px");
    art.style.setProperty("--print-y", y + "px");
    art.style.setProperty("--print-size", scale + "px");
    field.u.depth = .24 * blend;
    field.u.rings = rings ? Math.max(0, 2 * blend - 1) : 0;
    if (field.ok) {
      Object.assign(field.u,{cx:x, cy:y, scale});
    } else {
      // Move one SVG. Rebuilding its paths on each frame is costly on phones.
      still.style.transformOrigin = start.x + "px " + start.y + "px";
      still.style.transform = "translate(" + (x-start.x) + "px," + (y-start.y) +
        "px) scale(" + scale/start.scale + ")";
    }
  }

  function advance(now) {
    pending = 0;
    const dt = Math.min(50, Math.max(0, now - previous));
    previous = now;
    progress = mix(progress, target, 1 - Math.exp(-dt / settleMs));
    if (Math.abs(progress - target) < .001) progress = target;
    draw();
    if (progress !== target) pending = requestAnimationFrame(advance);
  }

  function follow() {
    if (field.reduced) return;
    target = Math.max(0, Math.min(1, scrollY / distance));
    if (!pending && progress !== target) {
      previous = performance.now();
      pending = requestAnimationFrame(advance);
    }
  }

  function measure() {
    const h = art.clientHeight;
    const small = stacked.matches;
    distance = Math.max(1, cash.offsetTop);
    start = {
      x:innerWidth * (small ? .52 : .731),
      y:small ? h * .44 : innerHeight * .48,
      scale:small ? Math.min(innerWidth * .31, h * .235) : Math.min(innerWidth * .165, innerHeight * .239),
    };
    end = {
      x:innerWidth * (small ? .25 : .77),
      y:small ? chapterArt.clientHeight * .555 : innerHeight * .435,
      scale:small ? Math.min(innerWidth * .142, chapterArt.clientHeight * .205) : Math.min(innerWidth * .123, innerHeight * .176),
    };
    Object.assign(field.u, {
      intro:1, cycles:Math.max(16, Math.min(46, start.scale / (start.scale < 160 ? 6.2 : 7.4))),
      cx:start.x, cy:start.y, scale:start.scale,
    });
    if (field.reduced || progress === undefined) {
      if (pending) cancelAnimationFrame(pending);
      pending = 0;
      progress = field.reduced ? Number(inside) : Math.max(0, Math.min(1,scrollY/distance));
      field.u.unwind = mix(.385, .21, progress);
    }
    draw();
    field.still();
    follow();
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
    measure();
    field.start();
  }
  motion.onclick = () => { paused = !paused; sync(); };
  preference.addEventListener("change", sync);
  addEventListener("resize", measure);
  addEventListener("scroll", follow, {passive:true});
  new ResizeObserver(measure).observe(cover);
  document.addEventListener("storyprint", ({detail:{tone,count,current}}) => {
    inside = current > 0;
    const color = tone === "review" ? ink.green : ink[tone];
    rings = Boolean(color && tone !== "violet");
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
    const opening = play.matches(":hover, :focus-visible") ? .66 : .385;
    field.u.unwind += (mix(opening,.21,blend) - field.u.unwind) * .055;
    field.velIn = (scrollY - last) * .55;
    last = scrollY;
    if (inside && !audio.paused && audio.storyPeaks && audio.duration) {
      const peaks = audio.storyPeaks;
      field.feed("samjho",(peaks[Math.floor(peaks.length * audio.currentTime / audio.duration)] || 0) * .56);
    }
  };
  sync();
})();
