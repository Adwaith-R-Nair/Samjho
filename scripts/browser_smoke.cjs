// Run via python -m scripts.browser_smoke. All inputs and microphone responses are synthetic.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const port = Number(process.argv[2]);
assert(Number.isInteger(port) && port > 0 && port <= 65535);
const baseURL = "http://127.0.0.1:" + port;

async function exercise(browser, width, height) {
  const context = await browser.newContext({
    baseURL, viewport: { width, height }, reducedMotion: "reduce",
    isMobile: width < 600, hasTouch: width < 600,
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.setDefaultTimeout(10000);
  const go = url => page.goto(url, { waitUntil: "domcontentloaded" });
  const id = name => page.locator("#" + name);
  const click = name => id(name).click();
  const wait = (name, hasText) => id(name).filter({ hasText }).waitFor();

  async function checkScreen() {
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    assert(overflow <= 1, "Horizontal overflow on " + page.url());
    await page.addScriptTag({ path: require.resolve("axe-core/axe.min.js") });
    const issues = await page.evaluate(async () => {
      const rules = { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21aa"] };
      const result = await axe.run(document, { runOnly: rules });
      return result.violations.map(v => [v.id, v.nodes.map(n => n.target)]);
    });
    assert.deepEqual(issues, []);
  }

  const status = await (await page.request.get("/api/status")).json();
  for (const channel of ["phone", "voice", "extract", "record", "replay"]) {
    assert.equal(status[channel].ready, false, "Expected an isolated instance");
  }
  await go("/");
  await wait("playStory");
  await checkScreen();
  assert.equal(await id("live").getAttribute("href"), "/stage?lang=en");
  if (width === 390) {
    await click("menu");
    assert(await id("guide").evaluate(a => document.activeElement === a));
    await page.keyboard.press("Escape");
    assert(await id("menu").evaluate(a => document.activeElement === a));
  }
  assert.equal(await id("clip").getAttribute("src"), null);
  assert(await page.evaluate(() => document.documentElement.scrollHeight > 2 * innerHeight));
  // The same print travels with the first panel, in either direction. No autoplay.
  await page.emulateMedia({ reducedMotion:"no-preference" });
  const sizes = [];
  for (const progress of [.25, .48, .56, .8, .35, 0]) {
    await id("cash").evaluate((panel,t) => scrollTo(0, panel.offsetTop*t), progress);
    await page.waitForFunction(t => {
      const value = document.querySelector("#art").style.getPropertyValue("--journey");
      return value && Math.abs(Number(value) - t*t*(3-2*t)) < .025;
    }, progress);
    sizes.push(await id("art").evaluate(art => parseFloat(art.style.getPropertyValue("--print-size"))));
    assert(await id("clip").evaluate(clip => clip.paused));
  }
  assert(sizes[0] > sizes[1] && sizes[1] > sizes[2] && sizes[2] > sizes[3]);
  assert(sizes[4] > sizes[1] && sizes[5] > sizes[0]);
  await page.emulateMedia({ reducedMotion:"reduce" });
  await id("cash").evaluate(panel => panel.scrollIntoView({behavior:"instant"}));
  await wait("copy", "48,410");
  assert(await id("clip").evaluate(clip => clip.paused));
  await id("cover").evaluate(panel => panel.scrollIntoView({behavior:"instant"}));
  await wait("playStory");
  await id("playStory").focus();
  await page.keyboard.press("Enter");
  await wait("copy", "48,410");
  await page.waitForFunction(() => !document.querySelector("#clip").paused);
  assert(await id("weather").isHidden());
  await click("pause");
  await click("slow");
  assert.equal(await id("clip").evaluate(c => c.playbackRate), 0.8);
  await id("seek").press("End");
  await checkScreen();
  await page.locator("#actions button").first().click();
  await wait("headline", "4,500");
  if (width === 1366) {
    await page.emulateMedia({ reducedMotion:"no-preference" });
    await wait("weather");
    await page.waitForFunction(() => {
      const canvas = document.getElementById("weather");
      return canvas.getContext("2d").getImageData(0,0,canvas.width,canvas.height).data.some(n => n);
    });
    await click("pause");
    const still = await id("weather").evaluate(c => c.toDataURL());
    await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
    assert.equal(await id("weather").evaluate(c => c.toDataURL()) === still, true);
    await page.emulateMedia({ reducedMotion:"reduce" });
    await id("weather").waitFor({state:"hidden"});
    await page.waitForFunction(() => document.getElementById("weather").hidden);
  }
  await page.getByRole("button", {name:"Enough",exact:true}).click();
  await wait("copy", "120");
  assert.equal(await page.locator(".weeks span").count(), 5);
  await checkScreen();
  await page.getByRole("button", {name:"Short",exact:true}).click();
  await wait("headline", "975 short");
  await page.locator("#actions button").first().click();
  await wait("copy","Private review");
  await checkScreen();
  await page.getByRole("button", {name:"Refusal"}).click();
  await wait("copy","Declined");
  await id("language").selectOption("ml");
  await wait("copy","വായ്പ");
  assert.equal(await id("invest").getAttribute("href"), "/invest?lang=ml");
  await page.getByRole("button", {name:"അധിക പണം"}).click();
  await wait("copy","സ്വകാര്യ പരിശോധന");
  await page.evaluate(() => sessionStorage.setItem("samjho_receipt","untouched"));
  await page.getByRole("button", {name:"വീണ്ടും കേട്ടത് എന്നതിന്റെ രസീത് പരിശോധിക്കുക"}).click();
  await wait("checkTitle", "Signature verified");
  await wait("reviewStatus", "Needs a person");
  await wait("choice", "No agreement recorded");
  assert.equal(await page.evaluate(() => sessionStorage.getItem("samjho_receipt")), "untouched");
  await click("changeReview");
  await wait("bitCount", "of 256 bits changed");
  const storyReceipt = await page.evaluate(() => JSON.parse(sessionStorage.getItem("samjho_story_receipt")));
  const digest = doc => require("node:crypto").createHash("sha256")
    .update("Samjho receipt v2\n" + JSON.stringify(doc, Object.keys(doc).sort())).digest();
  const before = digest(storyReceipt.document);
  const after = digest({...storyReceipt.document, review_needed:false});
  const distance = before.reduce((n, b, i) => n + (b ^ after[i]).toString(2).replaceAll("0","").length, 0);
  assert.equal(await id("bitCount").textContent(), distance + " of 256 bits changed");
  assert(await id("ticket").isHidden());
  assert(await id("impressions").isVisible());
  await checkScreen();
  await click("restore");
  await wait("checkTitle", "Signature verified");
  assert(await id("impressions").isHidden());
  if (width === 390) {
    await go("/");
    await page.route("**/api/guide", route => route.abort(), {times:1});
    await click("playStory");
    await wait("headline", "unavailable");
    await checkScreen();
    await page.route("**/static/spoken/*", route => route.abort());
    await page.getByRole("button", {name:"Try again"}).click();
    await wait("audioNotice","Audio unavailable");
    await wait("caption", "forty-eight");
    await page.unroute("**/static/spoken/*");
    let release;
    const gate = new Promise(resolve => { release = resolve; });
    await page.route("**/api/guide", async route => { await gate; await route.continue(); }, {times:1});
    await page.locator("#actions button").first().click();
    await wait("loading");
    await page.locator('[data-scene="3"]').click();
    await wait("copy","Private review");
    release();
    await page.getByRole("button", {name:"More time"}).click();
    await wait("copy","Later");
    assert(await id("clip").evaluate(c => c.paused && !c.getAttribute("src")));
    await click("back");
    await wait("playStory");
  }
  // One print carries all five checks, even with motion disabled. Correcting one
  // figure cannot repaint the others. The private decision has no grade.
  await go("/stage?lang=en");
  await wait("loanTools");
  await click("type");
  await wait("reply");
  const bands = () => page.locator("#stillField [data-check]").evaluateAll(nodes => nodes.map(n => n.dataset.check));
  const answer = async text => {
    await id("reply").fill(text);
    await id("reply").press("Enter");
    await page.waitForFunction(() => document.querySelector("#reply").value === "");
  };
  assert.equal(await page.locator("#voiceArt canvas").count(), 1);
  assert.deepEqual(await bands(), Array(5).fill("grey"));
  await answer("yes");
  await answer("50000 in hand, 1590 fee, 1000 every week, 56940 total");
  const mixed = ["red", "green", "amber", "green", "green"];
  assert.deepEqual(await bands(), mixed);
  const speakers = await page.locator("#dialogue article").evaluateAll(rows =>
    rows.map(row => [row.dataset.speaker, getComputedStyle(row).textAlign, getComputedStyle(row.querySelector("p")).color]));
  assert.equal(speakers[0][0], "heard");
  assert.deepEqual(speakers.map(row => row[1]), ["right", "left"]);
  assert.notEqual(speakers[0][2], speakers[1][2]);
  await click("focusView");
  assert.deepEqual(await bands(), mixed);
  assert.equal(await id("stillField").evaluate(svg =>
    new Set([...svg.querySelectorAll("[data-check]")].map(p => getComputedStyle(p).stroke)).size), 3);
  await checkScreen();
  const shader = width === 1366 && await page.evaluate(() => Boolean(window.samjhoField?.ok));
  if (shader) {
    await page.emulateMedia({reducedMotion:"no-preference"});
    await wait("printLeaders");
    assert.deepEqual(await page.locator("#printLeaders text").allTextContents(), ["1","2","3","4","5"]);
    assert.deepEqual(await page.locator("#printLeaders g").evaluateAll(nodes =>
      nodes.map(n => n.classList[0])), mixed);
  }
  await answer("48409");
  await wait("dialogue", "Almost correct. You receive Rs 48,410.");
  assert.deepEqual(await bands(), ["almost", "green", "amber", "green", "green"]);
  await answer("1095");
  await wait("inkCaption", "Almost correct");
  await wait("inkCaption", "₹48,410");
  assert.deepEqual(await bands(), ["almost", "green", "green", "green", "green"]);
  await wait("factSeals", "Almost");
  if (shader) {
    await page.waitForFunction(() => {
      const field = window.samjhoField;
      return field.facts[0].a === 1 && field.facts[0].g > field.first[0].g &&
        field.facts[2].a === 1 && field.facts[2].r < field.first[2].r;
    });
    await page.emulateMedia({reducedMotion:"reduce"});
    await wait("stillField");
    assert(await id("printLeaders").isHidden());
  }
  await page.keyboard.press("Escape");
  await wait("score", "5 / 5");
  await wait("checks", "Almost");
  await answer("yes");
  await wait("inkCaption", "Private response");
  assert.deepEqual(await bands(), Array(5).fill("grey"));
  await click("hang");
  await wait("decision");

  await go("/stage?lang=ml");
  await wait("loanTools");
  await checkScreen();
  await page.keyboard.press("Tab");
  assert(await page.evaluate(() => document.activeElement.matches(":focus-visible")));
  await click("play");
  await click("pause");
  await click("focusView");
  await wait("focusView","Exit focus");
  assert.equal(await page.locator("#factSeals li").count(), 5);
  await checkScreen();
  await page.keyboard.press("Escape");
  assert(await id("factSeals").isHidden());
  await click("next");
  assert.equal(await id("dialogue").evaluate(log => log.scrollTop), 0);
  await click("skip");
  await wait("decision", "No");
  assert(await id("decision").evaluate(node => node === document.activeElement));
  await wait("reason", "4/5");
  await wait("reason", "Needs a person");
  await click("verify");
  await wait("verification", "VALID");
  await click("edit");
  await wait("verification", "TAMPERED");
  await checkScreen();

  await click("ticket");
  await wait("checkTitle", "Signature verified");
  await wait("ticket");
  await wait("reviewStatus", "Needs a person");
  await click("changeReview");
  await wait("checkTitle", "Change detected");
  assert(await id("ticket").isHidden());
  await click("restore");
  await wait("checkTitle", "Signature verified");
  await wait("reviewStatus", "Needs a person");
  await checkScreen();
  await click("change");
  await wait("checkTitle", "Change detected");
  assert(await id("ticket").isHidden());
  await click("restore");
  await wait("checkTitle", "Signature verified");
  const download = page.waitForEvent("download");
  await click("saveReceipt");
  const file = await (await download).path();
  const copy = JSON.parse(fs.readFileSync(file));
  assert.equal(copy.document.decision, "declined");
  assert.equal(copy.document.schema, 2);
  assert.equal(copy.document.review_needed, true);
  assert(!("entries" in copy.document));
  await go("/proof");
  await wait("choose");
  await id("receiptFile").setInputFiles(file);
  await wait("checkTitle", "Signature verified");
  copy.document.decision = "given";
  await id("receiptFile").setInputFiles({
    name: "edited.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(copy)),
  });
  await wait("checkTitle", "Signature mismatch");

  await go("/lab");
  await wait("trial");
  await checkScreen();
  await id("language").selectOption("en");
  await wait("trial");
  for (const name of ["reply", "second"]) {
    await id(name).fill("I was told to say yes.");
    await id(name).press("Enter");
  }
  await wait("trial", /unfinished check/i);

  await go("/guide");
  await wait("response", "rupees");
  await wait("listen");
  await checkScreen();
  await click("speed");
  await click("listen");
  await wait("listen", "Pause");
  assert.equal(await id("clip").evaluate(c => c.playbackRate), 0.8);
  await click("listen");
  await id("available").press("Home");
  await wait("balance", "1,095 short");
  await page.locator("#prompts button").last().click();
  await wait("schedule", "4 due");
  await page.locator("#predictions button").first().click();
  await wait("schedule", "₹120 left");
  await wait("schedule", "5 due");
  await wait("math", "4 × ₹1,095 = ₹4,380");
  await checkScreen();
  await page.locator("#predictions button").nth(1).click();
  await wait("schedule", "₹975 short");
  await wait("math", "5 × ₹1,095 = ₹5,475");
  assert(await id("predictions").isHidden());
  await click("showDates");
  await wait("datePair", "Gap starts 29 Mar");
  await wait("datePair", "₹120 left");
  await checkScreen();
  await id("monthlyFunds").press("End");
  await wait("shortCount", "Short in 0");
  await page.keyboard.press("Escape");
  assert(await id("calendar").isHidden());
  assert(await id("showDates").evaluate(el => document.activeElement === el));
  await checkScreen();
  await id("language").selectOption("ml");
  await wait("translation", "rupees");
  assert(await id("month").isHidden());
  await page.locator("#loans button").last().click();
  await wait("translation", "thirty thousand");
  await page.locator("#prompts button").nth(3).click();
  await wait("translation", "unspecified");
  await click("theme");
  await checkScreen();
  await click("begin");
  await wait("terms");
  assert.equal(await id("language").inputValue(), "ml");
  assert.equal(await id("loan").inputValue(), "SAMPLE-JLG-30000");
  await click("type");
  await id("reply").fill("അതെ");
  await id("reply").press("Enter");
  await wait("phase", "explanation");
  await click("hang");
  await click("reviewLink");
  await wait("verdict", "INCOMPLETE");
  await page.locator("#handoff summary").click();
  await click("checkStep");
  await wait("stepOutcome", "Blocked");
  await id("nextStep").selectOption("stop");
  await click("checkStep");
  await wait("stepOutcome", "Matches the record");
  await checkScreen();
  await id("filter").selectOption("HOLD_REVIEW");
  await wait("action", "Independent grievance officer");
  assert.equal(await id("stepOutcome").textContent(), "");
  await page.locator("#handoff summary").click();
  await id("nextStep").selectOption("approve");
  await click("checkStep");
  await wait("stepOutcome", "Blocked");
  await id("nextStep").selectOption("protect");
  await click("checkStep");
  await wait("stepOutcome", "Matches the record");
  await id("filter").selectOption("");
  await page.locator("#insights summary").click();
  await page.locator("#insights button").filter({ hasText: "Synthetic" }).first().click();
  await wait("insights", /cash in hand/i);
  await checkScreen();
  await page.locator("#insights button").filter({ hasText:"Hear two ways" }).click();
  await page.locator("#pilotPair button").first().waitFor();
  await id("pilotFact").selectOption("deductions");
  await id("pilotLang").selectOption("hi");
  await wait("pilotPair", "बीमा");
  await checkScreen();
  await click("blindPlay");
  assert(await id("pilotPair").isHidden());
  assert(await id("recalled").isDisabled());
  await checkScreen();
  await wait("answerKey", "1,590");
  await click("noReply");
  await wait("pilotPair", "1 no response");
  await id("pilotLang").selectOption("en");
  assert(!(await id("pilotPair").textContent()).includes("1 no response"));
  await id("pilotLang").selectOption("hi");
  await wait("pilotPair", "1 no response");
  await click("blindPlay");
  await click("discard");
  await wait("pilotPair", "1 no response");
  await click("resetCounts");
  assert(!(await id("pilotPair").textContent()).includes("1 no response"));
  await click("costMode");
  await click("exampleCost");
  await wait("costResult", "₹9.00 per completed check");
  await wait("costResult", "₹720.00 total");
  await wait("costSource", "Fictional");
  await checkScreen();
  await id("finishedCount").fill("101");
  await wait("costResult", "cannot exceed");
  await id("finishedCount").fill("0");
  await wait("costResult", "at least one");
  await id("finishedCount").fill("40");
  await wait("costResult", "₹18.00 per completed check");
  await click("resetCost");
  await wait("costResult", "Enter all six");
  await click("wordMode");
  await page.locator("#pilot summary").click();

  await go("/invest");
  await wait("dipValue","14,223");
  await wait("rallyValue","10,546");
  await wait("five","475 short");
  await checkScreen();
  const cursor = page.locator("#chart [role=slider]");
  await cursor.press("End");
  assert.equal(await cursor.getAttribute("aria-valuenow"), "13");
  await click("crash");
  await wait("dipValue","11,378");
  await wait("rallyValue","8,436");
  await click("quiz");
  await wait("topic","Quick check");
  await click("yes");
  await wait("topic","Try again");
  await click("no");
  await wait("yes","More units");
  await click("yes");
  await wait("topic","Practice complete");
  await id("question").fill("Invest 2000 a month");
  await id("question").press("Enter");
  await wait("four","380 short");
  await id("question").fill("Explain NAV");
  await id("question").press("Enter");
  await wait("response","Net asset value");
  await id("question").fill("Repeat");
  await id("question").press("Enter");
  await wait("response","Net asset value");
  assert.equal(await id("amount").inputValue(), "2000");
  await click("reset");
  await wait("dipValue","14,223");
  assert.equal(await cursor.getAttribute("aria-valuenow"), "7");
  await id("language").selectOption("hi");
  await wait("translation","12,000");
  await wait("response","मुनाफ़ा");
  await checkScreen();
  await id("language").selectOption("ml");
  await wait("response","ലാഭം");
  await id("question").fill("മാസം രണ്ടായിരം രൂപ");
  await id("question").press("Enter");
  await wait("paid","24,000");
  await click("quiz");
  await wait("no","ഇല്ല");
  await click("no");
  await wait("yes","കൂടുതൽ യൂണിറ്റ്");
  await click("yes");
  await wait("topic","പരിശീലനം പൂർത്തിയായി");
  await checkScreen();

  if (width === 390) {
    // Simulate permission arriving after cancellation. Never request a real mic.
    await page.route("**/api/status", async route => {
      const json = await (await route.fetch()).json();
      json.voice.ready = true;
      await route.fulfill({ json });
    });
    await go("/invest");
    await page.evaluate(() => {
      navigator.mediaDevices.getUserMedia = () => new Promise(r => { window.allowMic = r; });
    });
    await click("talk");
    await page.evaluate(() => {
      window.dispatchEvent(new PageTransitionEvent("pagehide", {persisted: true}));
      window.allowMic({ getTracks: () => [{ stop() { window.trackStopped = true; } }] });
    });
    await page.waitForFunction(() => window.trackStopped && !window.samjhoVoice.active() &&
      !document.querySelector("#question").disabled && document.querySelector("#voiceEnd").hidden);
    await go("/guide");
    await page.evaluate(() => {
      navigator.mediaDevices.getUserMedia = () => new Promise(r => { window.allowMic = r; });
    });
    await click("talk");
    await click("voiceEnd");
    await page.evaluate(() => {
      window.allowMic({ getTracks: () => [{ stop() { window.trackStopped = true; } }] });
    });
    await page.waitForFunction(() => window.trackStopped && !window.samjhoVoice.active());
    await go("/stage?lang=en");
    await page.locator("#rehearsal summary").click();
    await id("countAttempts").check();
    await page.evaluate(() => {
      navigator.mediaDevices.getUserMedia = async () => { throw new DOMException("Denied", "NotAllowedError"); };
    });
    await click("mic");
    await wait("phase", "Session unavailable");
    await wait("attemptTotals", "1 attempt");
    await id("attemptMark").selectOption("failed");
    await wait("attemptTotals", "1 failed");
    await checkScreen();
    await click("reset");
    await page.locator("#rehearsal summary").click();
    await wait("attemptTotals", "1 failed");
    await click("clearAttempts");
    await wait("attemptTotals", "No attempts");
    assert(!(await id("countAttempts").isChecked()));
  }
  assert.deepEqual(errors, []);
  await context.close();
  console.log("Passed", width, height);
}

(async () => {
  const browser = await chromium.launch({ channel: "chrome", headless: true });
  try {
    for (const [w, h] of [[390, 844], [1366, 768], [1440, 900]]) await exercise(browser, w, h);
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
