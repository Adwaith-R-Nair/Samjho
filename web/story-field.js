// Share the original procedural print with Classic. Chapters have their own audio-driven art.
(() => {
  if (!window.VoiceField) return;
  const canvas = document.getElementById("field");
  const still = document.getElementById("fieldFallback");
  const motion = document.getElementById("motion");
  const preference = matchMedia("(prefers-reduced-motion: reduce)");
  const stacked = matchMedia("(max-width:760px),(max-aspect-ratio:9/10)");
  const field = new VoiceField(canvas, {reduced:preference.matches, fallbackSvg:still});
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
    field.still();
  }

  function sync() {
    field.reduced = preference.matches || paused;
    motion.hidden = preference.matches || !field.ok;
    const label = paused ? "Play animation" : "Pause animation";
    motion.setAttribute("aria-label", label);
    motion.title = label;
    motion.querySelector("use").setAttribute("href", paused ? "#triangle" : "#bars");
    place();
    field.start();
  }
  motion.onclick = () => { paused = !paused; sync(); };
  preference.addEventListener("change", sync);
  addEventListener("resize", place);
  // Returning to the cover after rotating a phone changes the available height.
  document.getElementById("back").addEventListener("click", place);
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
  field.onFrame = () => {
    const target = play.matches(":hover, :focus-visible") ? .66 : .385;
    field.u.unwind += (target - field.u.unwind) * .055;
  };
  sync();
})();
