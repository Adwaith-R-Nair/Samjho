# Samjho: her voice, not her thumb

> **Finalist.** Samjho is shortlisted for the in-person finale of the Scaler x Wispr Flow "India Runs on Voice"
> national hackathon, chosen from entries across India after Round 2 (finale: 13 Dec 2026, Scaler campus,
> Bengaluru).

**She can get every number right and still say no.** Samjho helps someone understand a weekly loan
by voice before deciding. It explains which fees come out, asks for the facts in the borrower's own
words and records the decision separately. It also shows a reviewer which explanation needs work.

A ₹50,000 offer can mean ₹48,410 in hand and ₹56,940 to repay. Our two examples are synthetic arithmetic exercises. They do not represent approved offers or a lender's pricing policy.
The [NCAER study for MFIN, pp. 84 and 85](https://ncaer.org/wp-content/uploads/2026/04/MFIN-NCAER_Study_2026.pdf#page=84)
found a striking gap between recall of an instalment and recall of a processing fee. Samjho checks
combined deductions during the conversation. Later recall and impact on real borrowers remain open.

**V2 demo** · [Play the story](http://localhost:7860/) · [Compare](http://localhost:7860/guide) · [Talk](http://localhost:7860/stage) ·
[Try a reply](http://localhost:7860/lab) · [Check a receipt](http://localhost:7860/proof) ·
[Review](http://localhost:7860/lender) · [Run locally](#run-it)

The original prototype was built during the Scaler x Wispr Flow "India Runs on Voice" hackathon, Round 2 (27 to 30 Nov 2026), entirely by voice
with Wispr Flow ([how](docs/FLOW_LOG.md)). Theme: Livelihoods and small business. All loan examples use invented details.

**Demo video (2:51):** https://youtu.be/Qfu7QaUBOe0, two real Hindi phone calls with a consenting volunteer, from
her first answer to her sealed consent.

## Play the story

Select English, Hindi or Malayalam beta and press **Play story**. The first two chapters play captioned
synthetic explanations. Try **Enough** for four payments and **Short** for five. The third chapter
uses text to compare two fictional sessions with identical scores. An extra payment demand changes what
happens to the very same agreement. Open either signed receipt, change its review status on a copy,
then restore the original. **Try your own reply** opens the lab. **Conversation** starts a separate test.

The story runs locally with the server, without provider keys or a microphone. Illustrations, sound
and fonts are bundled. The illustrations depict a fictional caller. Font licenses are in
[web/print](web/print). The [classic interface](http://localhost:7860/classic) still uses external resources.

## What changed for the finale

| From the original prototype | V2 |
|---|---|
| One weekly example | Compare two offers, try a lean week, or reconcile a synthetic statement before starting a supported conversation. |
| Hindi and English | The stage adds Malayalam beta for both built-in examples. The guide has 48 fixed synthetic audio clips in three languages with slower playback. |
| A turn-by-turn explanation | Ask for the figures again before deciding. The reply lab compares a reference answer with a judge's own spoken or typed ending. |
| A linked transcript | Keep the sensitive record separate from a signed receipt. Verify the receipt locally in a browser, or offline against a trusted key. |
| Individual results | The review screen separates first answers, repairs, decision and unresolved concerns. Compare fact-level misses in synthetic or live tests separately. |

The [payment calendar](http://localhost:7860/guide#calendar) shows why the weekly amount alone can mislead.
Try sample A starting on 1 February 2027. After four payments there is ₹120 left. On 29 March the fifth payment takes the example ₹975 over budget.
Change the date or amount locally. The budget resets each month and assumes no holiday shifts or late charges.

### Two-minute walkthrough

1. On **Loan guide** choose A, play the cash explanation and press Slower. With ₹800 after
   essentials, one weekly payment leaves sample A ₹295 short and B ₹115 left. The slider value stays
   in the browser. The guide never recommends a loan.
   Choose **Test me** or say it to the guide. Imagine ₹4,500 after essentials.
   Four payments of ₹1,095 leave ₹120. A fifth makes the same month ₹975 short.
   Say “I have enough”, “I fall short” or “Show me”. Sample B changes both the figures
   and the order of questions. A practice answer never counts as a loan decision.
2. Open [Malayalam on the stage](http://localhost:7860/stage?lang=ml), play the synthetic example
   and choose **Focus view** to project the payout correction. Choose **See outcome** to see 4/5 become 5/5, then No.
3. Open the signed receipt. Change the decision or review status on a copy and restore it. The browser checks the
   signature without uploading a file. The two circular patterns show which bits of the message hash changed. A saved receipt still reveals figures, choice and whether someone needed to review the case at close. It omits the reason.
4. Try “I was told to say yes” in **Try a reply**, in English. Repeat it. Look for a callback.
   The lab exercises the decision rules and never creates a review row.
5. In **Try a reply**, enter “They asked for extra money.” Then try “I agree.” The
   agreement is withheld. Repeat the test with “No” as the second answer. The refusal stands. The lab
   simulates the flag without creating a formal complaint or sending a message.
6. In **Review**, open **What to explain again**. Compare checked, missed, corrected and unresolved
   counts. Sample outcomes are interface examples, never field metrics.

## Start with the live stage

Open [the local stage](http://localhost:7860/stage) after startup. Use the phone with permission, speak in the
browser or type. Without keys, choose **Understands, then declines** and **Play example**. The nine standard examples and one Malayalam
walkthrough use the same rules as a call. Pause or step through a correction, select a fact to see its rule,
then verify the record. **Edit one word** tests a disposable copy. Press **T** to switch contrast.

In **Review**, choose **Test a staff decision**. Try to redial a caller who said no.
A refusal closes the request. A separate private report still needs independent handling.
The exercise checks the stored record, contacts nobody and makes no decision about lending.
Run `python scripts/recovery_drill.py` to [recover a minimal encrypted instruction](docs/RECOVERY.md)
after an abrupt exit. Local storage is optional and off by default.

On [Stage](http://127.0.0.1:7860/stage) try “one question at a time”. A new conflicting
amount can reopen an earlier answer. A recognised personal payment report, even early in
the call, can block agreement without silencing a refusal. The phone guard rechecks an
ambiguous reply that began before the prompt played. A transport event cannot prove delivery.

Use **Device rehearsal** before starting a mic or phone test with permission. Mark each
attempt before **New session**. Failed starts count. The optional tab tally separates
operator observations from records received. [Testing notes](docs/TESTING.md) explain the limits.

Open the [review queue](http://localhost:7860/lender) from a finished session. Compare first and final
understanding with the borrower's decision. Filter callbacks and holds, verify the stored copy or print a
summary without the transcript. The nine standard walkthroughs link to separate synthetic examples with their own seals. The Malayalam walkthrough opens the general queue.
Live tests are separate. If configured, the judge code unlocks the full queue. Without it configured, each browser
sees only its own tests plus the examples. Restarting clears the queue. No cases are sent to anyone.

### Try a statement with a missing ₹500

On the stage, select **Check a KFS**, then **Example with one wrong figure** and **Check figures**.
The ₹30,000 example pays out ₹28,500 after a ₹600 fee and ₹400 insurance. That leaves ₹500 unexplained.
The checker refuses it before a call can start. Select **Example KFS**, check again and choose **Use this loan**.
The corrected payout is ₹29,000. Fifty weekly payments of ₹685 total ₹34,250. Type or use a consented
phone call. The stage mic accepts both built-in loans. The classic view and walkthroughs use the first sample.

Use synthetic inputs only. This checks the stated sums and whether the speech rules can distinguish the amounts.
It does not recalculate APR or authenticate a document. The statement hash covers the entered fields.
If a judge code is set, enter it to check a typed statement.

## Check the deployed build

On Railway, match the first 12 digits of the Git commit to the `X-Samjho-Revision` header
on `/healthz`, then run the [hosted browser checks](docs/TESTING.md#check-the-public-build).

## Try it in 60 seconds

No `.env`, keys, accounts or tunnels needed.

- **Hosted demo** (may be an earlier revision) · https://samjho-production.up.railway.app, then **Type instead** (or Talk in the browser).
- **Local:** `docker compose up --build`, open http://localhost:7860/stage, click **Type instead**. The first build
  downloads dependencies and takes a few minutes.

Then play the borrower. The sample loan: Rs 50,000 sanctioned, Rs 1,590 cut (fee 1,000 + insurance 590),
**Rs 48,410 in hand**, **Rs 1,095 every week** for 52 weeks, **Rs 56,940 in total**.

1. Type `haan`: Samjho explains the loan in four short lines. Ask anything (`monthly kitna dena hai?`).
2. Type `aage`, then the classic misunderstanding:
   `pachaas hazaar haath mein aayenge aur har mahine hazaar rupaye bharne hain`.
   Expect: cash in hand **red** ("you said pachaas hazaar"), instalment **amber**, how often **red**; Samjho
   re-explains only those, quoting her words.
   A detailed explanation can also be graded before `aage`. It needs at least three facts, including cash in hand
   or the total identified in words. Questions and replies starting with a move-on cue like "okay" are skipped.
3. Answer its questions right (`48410`, `1590`, `1095`, `har hafte`, `56940`): each chip turns green, with praise.
4. `haan` (alone), `nahi` (nobody asked for money), `haan, main samajh gayi aur sahmat hoon`: the sealed record
   appears with both scores (right the first time she said it, right after Samjho) and the seal.
5. Download the record and verify it: `python scripts/verify_record.py samjho-record-<id>.json` prints VALID.
   Change any value in the file (her first score, say) and it prints TAMPERED.

Check the claims yourself, still with no keys, from a clone with Python 3.11+ (tests are not in the Docker image):
`pip install -r requirements-dev.txt`, then `python -m pytest -q` (3,288 tests) and `python -m eval.run_eval`
(71 of 71 checks on 53 answers we wrote, 0 false passes). CI runs both, plus a fresh-clone `docker compose up`
boot, on every push (`.github/workflows/ci.yml`).

## What works today

| | What happens | Where in the code |
|---|---|---|
| Talk in the browser | Hindi, Hinglish or English. The stage also offers Malayalam beta, one fact per turn. Speech uses Sarvam through Pipecat. | `app/voice.py`, `app/malayalam.py`, `web/voice.js` |
| Type instead | The same conversation and the same checks, no microphone, no keys | `POST /api/text/*` in `app/main.py` |
| Real phone call | With permission and a configured account, Twilio calls an Indian mobile at 8 kHz. The requesting browser can follow and end the call. Limits, explicit consent and a kill switch bound access. The original build ran on 15 calls to four Indian mobiles in November. V2 still needs a carrier rehearsal. | `app/phone.py`, `app/limits.py`, `web/phone.js` |
| Hindi and English questions | Questions can also interrupt teach-back and final consent. Fixed answers cover common requests (again and slower, how long, cash in hand, total, what else); anything else goes to Gemini fenced to the loan's own facts and numbers, or is noted for the lender | `app/answer.py` |
| Hindi and English conversation | Consent, the loan in four short lines with up to five questions, "explain it to someone close at home", then for each fact she missed: ask, re-explain with her own words and figures, re-check with a fresh question, with warm praise for each right answer; two rounds, then a human callback (never a block). "Are you alone?" before the private question. At final consent, recognised refusals, delay requests, coaching, listening cues, reluctance and affordability concerns take priority over yes words. A recognised coaching report blocks agreement for this session. A later refusal remains valid | `app/flow.py`, `app/lines.py` |
| Checked in code | Five facts (cash in hand, deductions, instalment, how often, total) judged against the loan with fixed tolerances. A word phone audio often swaps ("pachaas" or "pachpan") triggers a re-ask only when the other reading would change the verdict | `app/grade.py`, `app/loan.py` |
| Hindi numbers | "adtaalis hazaar chaar sau das", "पंद्रह सौ नब्बे", "dedh hazaar", "₹48,410", "forty eight thousand" | `app/hi_numbers.py` (544 tests) |
| Private question | Ask only after a privacy check. If interrupted, check again before repeating. A recognised demand, including a request for a specific sum, or an unfinished private check withholds agreement even with five facts right. The demo flags the case locally. | `Session._on_private` |
| Sealed record | Every turn is hash-chained with SHA-256; the record shows each fact, her words, how often it was re-explained, right on her first answer vs after Samjho, and her consent. Anyone can re-verify a downloaded record with `python scripts/verify_record.py file.json` | `app/record.py`, `Session.record()` |
| Runs anywhere | `docker compose up` with no keys shows the main screen; features that need a key say which key is not set | `app/config.py`, CI job `fresh-clone-boot` |

**Hosted demo, possibly an earlier revision · https://samjho-production.up.railway.app** (browser voice, typing and the sealed record; phone calls are switched off on the public link so
nobody can ring numbers on the demo account). See [docs/ROADMAP.md](docs/ROADMAP.md) for what comes next.

When she repeats both repayment options, asks about an amount, or gives competing figures, Samjho asks again.
A passing mention of next week during an amount answer does not earn schedule credit.
Every other week and twice a week differ from weekly. A denied amount like “not 48,410”
does not answer the payout question. Quoting the right amount as the basis of a fraction, someone else's payout or a total before interest can require a recheck. The statement supplies no late or bounce charges. A recognised question about a fine or a catch-up date stays open even if the borrower later says yes. A refusal still stands. Reports of unofficial payments can also be flagged when the speaker asks to stop in the same turn.
Questions about these amounts can leave a decision open for follow-up. Three empty fillers
at a fact check create a callback without using her two chances to correct a real answer.

## Numbers we measured

- **Off-script review.** A new 35-case synthetic check passed 28 cases on first exposure.
  It exposed problems with privacy, a contradictory term and natural wording. The same 35
  passed after fixes. The second result is regression evidence. See [testing](docs/TESTING.md).

- **Synthetic fact evaluation, zero false passes in this set.** A false pass is a fact marked understood when it was not. `eval/run_eval.py` over 53
  answers we wrote (Hindi, Devanagari, Hinglish, English, digits; right and wrong): 71 of 71 checks correct. A
  test fails the build on any false pass. These answers are synthetic; field phrases will be added and marked.
- **Round 2 reply time in the browser: about 1.05 s** after a yes or no and **about 1.3 s** after a number answer, from the
  end of her speech to the first reply audio, measured with live Sarvam by `scripts/voice_smoke.py`. Of that, 0.6 s
  or 0.9 s is a deliberate wait so she can finish ("pachaas ... hazaar").
- **Reply time on the first real phone calls (28 Nov): median 1.34 s** over 22 turns on two calls (about 1.05 s after a yes or no,
  about 1.35 s after a number), Twilio to an Indian mobile through a tunnel to a laptop in Bengaluru. One question
  answered by Gemini took 2.54 s; that question now has a fixed answer. The second call ran a full session to the
  sealed record in about 4 minutes. One early reading (16.4 s) was a timing error, not a pause: the clock had
  started at a sound made during the greeting; such readings are now dropped.
- **Real calls since:** 15 completed calls from the Twilio number to 4 Indian mobiles, 61 minutes in all (28 to
  30 Nov, Twilio call log); median reply 1.35 s over 38 turns on the 30 Nov calls. Two friends played borrowers,
  uncoached: one went from 2 of 5 facts on his first answer to 5 of 5 after Samjho, then refused the loan knowing
  every number; the other said all 5 right first time in English. A volunteer, uncoached, on two filmed calls (30 Nov): 3 of 5 on her first answer, 5 of 5 after Samjho; the first ended wrongly as "wants time" when she asked about the interest rate (fixed), the second with her consent. Every problem those calls found is in
  `docs/BUILD_LOG.md` with a test made from the exact transcript.
- **Hardening against real speech:** a simulator of 171 realistic borrower answers went from 69 automatic failures
  to 13 in a day (each remaining one explained).
- **V2 synthetic speech.** Two completed Malayalam runs on the browser audio transport went from 4/5 to 5/5 and ended with a refusal. The record and receipt verified in each. Earlier attempts exposed an amount tokenisation error and a dropped speech connection. The English voice guide compared both loans, answered a missed-week question and stopped. The English voice lab asked again after a coached response and heard a refusal. These were generated voices through live Sarvam services, with no telephone or human participants. Later rehearsals also failed, including one where the service split a spoken Malayalam instalment. After the payment and voice fixes a fresh generated Malayalam rehearsal completed all 11 turns with a verified refusal. Live Malayalam is still beta. See [the build log](docs/BUILD_LOG.md) for details.
- **3,288 automated tests**, run on every push with a fresh-clone docker boot.

## Run it

```
docker compose up --build
```

Open http://localhost:7860 for the story, http://localhost:7860/stage to talk or http://localhost:7860/classic for the original interface. The first build takes a few minutes. With no keys, "Type instead" works fully. For
voice, copy `.env.example` to `.env`
and add `SARVAM_API_KEY` (and optionally `GOOGLE_API_KEY`), then restart. The browser mic works on localhost
without HTTPS.

Without Docker (Python 3.11 or newer):

```
python -m venv .venv
.venv/Scripts/pip install -r requirements-dev.txt     # macOS/Linux: .venv/bin/pip
.venv/Scripts/python -m uvicorn app.main:app --port 7860
.venv/Scripts/python -m pytest -q
.venv/Scripts/python -m eval.run_eval
```

Real phone calls (optional, needs a paid Twilio account with a US number and India enabled in Voice Geo
Permissions): set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `MY_PHONE_NUMBER` and
`CALLS_ENABLED=true` in `.env`; give Twilio a public address with `cloudflared tunnel --url http://localhost:7860`
and put the printed https URL in `PUBLIC_BASE_URL`; restart. Without a Twilio account (but with
`SARVAM_API_KEY`), `python scripts/call_smoke.py --simulate` runs a whole call locally with live Sarvam speech,
faking only the dialler. Saving consented sessions as demo replays is off unless `RECORDING_ENABLED=true`.

If something goes wrong: port 7860 in use, pick another (`--port 7861` without Docker, or change the left side of
`ports` in `docker-compose.yml`); Docker not running, start Docker Desktop first; anything else,
`docker compose logs app`.

Call limits are read once when the call desk starts. Restart after changing them. Defaults allow one call per
number every 30 minutes, three per number per day, three per IP per hour and 40 per day overall. See
`.env.example` for the four optional overrides. Two concurrent calls remain the maximum.

## How it works

After 25 seconds without expected greeting or reply audio, the browser closes the mic and offers a retry. Quiet thinking time does not count. Speech goes through Sarvam transcription. Typed replies skip speech processing. Both go to the
session selected for the language. Code matches numbers to the statement, asks again where needed,
and records the decision separately. Optional Gemini answers some off-script Hindi and English
questions. The language model never grades an answer or decides consent.

### Compare two spoken explanations

Open [Review](http://localhost:7860/lender) and expand **What to explain again**. Select
**Synthetic** and follow the suggestion, or open **Test an explanation** directly. Play
two versions of any of five facts from sample A in Hindi or English. The 20 comparison
clips and 48 guide clips work with the local server and no provider keys.

For one fresh listener, face the screen away and press **Play one at random**. Ask the
question after playback and mark recall, a miss or no response. The facilitator judges the
answer. These counts stay in this tab by language and fact. They are separate from the
review queue and disappear on reload. This measures immediate recall only.

**Estimate cost** divides service, staff and other costs across all attempts by completed checks,
including refusals. The fictional example is editable. No provider prices or customer results
are assumed. [Pilot method](docs/PILOT.md) covers buyer questions and delayed recall.

### Does the weekly amount still match?

On the verified receipt, compare what someone reports with the signed weekly figure. Try **₹5 more**.
For sample A that means ₹1,100 instead of ₹1,095, a ₹260 difference if repeated across the same
52 weeks. Spoken recall allows rounding. This comparison is exact. It runs in the browser and
leaves the signed decision and review status untouched. It cannot verify collection, approve a
loan or enforce a contract. Use invented amounts only.

### Verify a receipt offline

New receipts sign the review status at close. This is separate from the choice and is never a lending decision. Older receipts verify with review status unavailable. The command prints verification on standard output and the verified status on standard error.

Save the receipt and get the issuer's public key independently. Pass the original full record
only when you are authorised to inspect it. The browser verifier checks the current server key.
A key and file from the same untrusted sender cannot establish who signed it.

```
python scripts/verify_receipt.py receipt.json --key public.txt
python scripts/verify_receipt.py receipt.json --key public.txt --record record.json
```

The default Ed25519 key lasts for one worker. To use the same issuer after a restart, provision a
private 32-byte Ed25519 seed as base64 in `SAMJHO_SIGNING_KEY` through secret storage. Leave it blank
for temporary signing. A malformed setting disables receipts. Never send anyone the private key.

## Project documents

- [Product requirements](docs/PRD.md) and [user stories](docs/USER_STORIES.md)
- [Architecture and sequence diagrams](docs/ARCHITECTURE.md), [HLD](docs/HLD.md) and [LLD](docs/LLD.md)
- [Tests and demo checks](docs/TESTING.md), [privacy and threats](docs/SECURITY.md)
- [Build log](docs/BUILD_LOG.md), [bugs and fixes](bugs.md), [roadmap](docs/ROADMAP.md) and [Wispr Flow log](docs/FLOW_LOG.md)

## Honest limits

- Vendors already read loan terms aloud and record a "yes". What Samjho adds is evidence of what she could
  explain back at that moment: her own words, numbers checked in code, and only her gaps re-explained. We do not
  claim to be first at teach-back.
- New records add one millisecond to timestamps rounded to a whole second so browser downloads retain the same
  JSON number format. The seal detects edits to entries and summary fields. It does not
  prove the transcript is what she said (speech to text can mishear), and anyone who recomputes the whole chain can
  forge a self-consistent record. The signed receipt protects a separately verifiable copy of that seal.
  A future lender would need independent key custody and retention.
- Consent uses language-specific phrase rules. Unseen wording can still fool them. A callback or review can
  stay open alongside a clear yes. The record reports understanding and consent separately. Our testers so far were two friends and a volunteer playing borrowers, not real
  borrowers.
- The earlier 171-answer borrower simulator ended with 13 automatic failures; none is a false pass or a wrongly sealed
  consent (they are safer outcomes than the script expected, and one deliberate re-ask), as
  `docs/BUILD_LOG.md` explains.
- In the browser the conversation is half duplex (she cannot interrupt), because a plain WebSocket has no echo
  cancellation and laptop speakers would feed the bot's voice back as hers.
- Two weekly samples and a typed demo statement. There is no lender connection or document import.

## Data and privacy

Use only fictional details. No identity document or bank account number is required. Anything
volunteered in speech or typed replies may enter the full record. Keep transcripts and audio private.
Recording is off by default. Visitors cannot browse replays over a tunnel. Only a direct loopback
connection and a separate configured demo folder outside the private replay tree can enable playback.

Use one worker. The browser that starts a session must retain its cookie. A judge code, if set,
unlocks the full review queue and controls calls and custom statement checks. Enter it in the page,
never in a URL. Clear the tab before handing the device to another person. The guide, lab and stage
can use paid speech services when configured. See the [security notes](docs/SECURITY.md).

## License

MIT
