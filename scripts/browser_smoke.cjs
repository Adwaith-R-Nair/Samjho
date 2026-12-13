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

  if (width === 390) {
    // Simulate permission arriving after cancellation. Never request a real mic.
    await page.route("**/api/status", async route => {
      const json = await (await route.fetch()).json();
      json.voice.ready = true;
      await route.fulfill({ json });
    });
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
