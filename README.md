# Samjho: her voice, not her thumb

> **Finalist.** Samjho is shortlisted for the in-person finale of the Scaler x Wispr Flow "India Runs on Voice"
> national hackathon, chosen from entries across India after Round 2 (finale: 13 Dec 2026, Scaler campus,
> Bengaluru).

**Before a microfinance borrower acknowledges her loan, Samjho explains it to her by voice in Hindi, asks her
to say it back in her own words, checks every number in code, re-explains only what she got wrong, and only then
records her spoken consent.**

Today that acknowledgement is a thumbprint, an OTP or an "I agree" tap, taken after a field officer reads the Key
Fact Statement aloud, often to a whole group. RBI's Deputy Governor called this "pseudo consent" on 13 Nov 2026.
Samjho replaces the tap with evidence of what she could explain back: what she said, what the loan says, and what
changed after Samjho explained it, sealed in a tamper-evident record. Code decides every grade and every consent;
an AI model (Gemini) only answers her unexpected questions, fenced to the loan's own numbers, and never grades.

Built during the Scaler x Wispr Flow "India Runs on Voice" hackathon, Round 2 (27 to 30 Nov 2026), entirely by voice
with Wispr Flow ([how](docs/FLOW_LOG.md)). Theme: Livelihoods and small business. The loan and the people are synthetic.

**Demo video (2:51):** https://youtu.be/Qfu7QaUBOe0, two real Hindi phone calls with a consenting volunteer, from
her first answer to her sealed consent.

## Start with the live stage

Open [the local stage](http://localhost:7860/stage) after startup. Use the phone with permission, speak in the
browser or type. Without keys, choose **Understands, then declines** and **Play example**. The nine synthetic
walkthroughs use the same rules as a call. Pause or step through a correction, select a fact to see its rule,
then verify the record. **Edit one word** tests a disposable copy. Press **T** to switch contrast.

Open the [review queue](http://localhost:7860/lender) from a finished session. Compare first and final
understanding with the borrower's decision. Filter callbacks and holds, verify the stored copy or print a
summary without the transcript. A walkthrough links to its matching synthetic example, which has its own seal.
Live tests are separate. If configured, the judge code unlocks the full queue. Without it configured, each browser
sees only its own tests plus the examples. Restarting clears the queue. No cases are sent to anyone.

### Try a statement with a missing ₹500

On the stage, select **Check a KFS**, then **Example with one wrong figure** and **Check figures**.
The ₹30,000 example pays out ₹28,500 after a ₹600 fee and ₹400 insurance. That leaves ₹500 unexplained.
The checker refuses it before a call can start. Select **Example KFS**, check again and choose **Use this loan**.
The corrected payout is ₹29,000. Fifty weekly payments of ₹685 total ₹34,250. Type or use a consented
phone call. The first sample remains the default for browser mic, the classic view and the guided examples.

Use synthetic inputs only. This checks the stated sums and whether the speech rules can distinguish the amounts.
It does not recalculate APR or authenticate a document. The statement hash covers the entered fields.
If a judge code is set, enter it to check a typed statement.

## Try it in 60 seconds

No `.env`, keys, accounts or tunnels needed.

- **Live:** https://samjho-production.up.railway.app, then **Type instead** (or Talk in the browser).
- **Local:** `docker compose up --build`, open http://localhost:7860, click **Type instead**. The first build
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
`pip install -r requirements.txt pytest`, then `python -m pytest -q` (1139 tests) and `python -m eval.run_eval`
(71 of 71 checks on 53 answers we wrote, 0 false passes). CI runs both, plus a fresh-clone `docker compose up`
boot, on every push (`.github/workflows/ci.yml`).

## What works today

| | What happens | Where in the code |
|---|---|---|
| Talk in the browser | Speak Hindi, Hinglish or English; Samjho answers in a Hindi or English (India) voice. Sarvam speech-to-text and text-to-speech on Pipecat | `app/voice.py`, `app/browser_serializer.py`, `web/voice.js` |
| Type instead | The same conversation and the same checks, no microphone, no keys | `POST /api/text/*` in `app/main.py` |
| Real phone call | Twilio calls any Indian mobile and the same conversation runs at 8 kHz; she can interrupt, is muted only while amounts are read; the requesting browser follows the call live. Rate limits, consent and a kill switch protect a public link. Proven on 15 real calls from a US Twilio number to 4 Indian mobiles (28 to 30 Nov), full sessions to the sealed record; the page that placed a call can end it | `app/phone.py`, `app/limits.py`, `web/phone.js` |
| Her questions | Questions can also interrupt teach-back and final consent. Fixed answers cover common requests (again and slower, how long, cash in hand, total, what else); anything else goes to Gemini fenced to the loan's own facts and numbers, or is noted for the lender | `app/answer.py` |
| The conversation | Consent, the loan in four short lines with up to five questions, "explain it to someone close at home", then for each fact she missed: ask, re-explain with her own words and figures, re-check with a fresh question, with warm praise for each right answer; two rounds, then a human callback (never a block). "Are you alone?" before the private question. At final consent, recognised refusals, delay requests, coaching, listening cues, reluctance and affordability concerns take priority over yes words | `app/flow.py`, `app/lines.py` |
| Checked in code | Five facts (cash in hand, deductions, instalment, how often, total) judged against the loan with fixed tolerances. A word phone audio often swaps ("pachaas" or "pachpan") triggers a re-ask only when the other reading would change the verdict | `app/grade.py`, `app/loan.py` |
| Hindi numbers | "adtaalis hazaar chaar sau das", "पंद्रह सौ नब्बे", "dedh hazaar", "₹48,410", "forty eight thousand" | `app/hi_numbers.py` (544 tests) |
| Private question | "Did anyone ask you for extra money?" A yes is held for the lender's grievance officer, not the field officer | `Session._on_private` |
| Sealed record | Every turn is hash-chained with SHA-256; the record shows each fact, her words, how often it was re-explained, right on her first answer vs after Samjho, and her consent. Anyone can re-verify a downloaded record with `python scripts/verify_record.py file.json` | `app/record.py`, `Session.record()` |
| Runs anywhere | `docker compose up` with no keys shows the main screen; features that need a key say which key is not set | `app/config.py`, CI job `fresh-clone-boot` |

**Live link: https://samjho-production.up.railway.app** (browser voice, typing and the sealed record; phone calls are switched off on the public link so
nobody can ring numbers on the demo account). See [docs/ROADMAP.md](docs/ROADMAP.md) for what comes next.

When she repeats both repayment options, asks about an amount, or gives competing figures, Samjho asks again.
A passing mention of next week during an amount answer no longer earns schedule credit. Three empty fillers
at a fact check create a callback without using her two chances to correct a real answer.

## Numbers we measured

- **False passes: 0.** A false pass is a fact marked understood when it was not. `eval/run_eval.py` over 53
  answers we wrote (Hindi, Devanagari, Hinglish, English, digits; right and wrong): 71 of 71 checks correct. A
  test fails the build on any false pass. These answers are synthetic; field phrases will be added and marked.
- **Reply time in the browser: about 1.05 s** after a yes or no and **about 1.3 s** after a number answer, from the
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
- **1139 automated tests**, run on every push with a fresh-clone docker boot.

## Run it

```
docker compose up --build
```

Open http://localhost:7860. The first build takes a few minutes. With no keys, "Type instead" works fully. For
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

```
browser mic or typing --> speech-to-text (Sarvam saaras:v4, codemix) --> Session (app/flow.py)
                                                                          |  grade.py + hi_numbers.py
                                                                          |  decide green / amber / red in code
UI panel <-- events (say, heard, fact, case, record, latency) <-----------+
speaker  <-- text-to-speech (Sarvam bulbul:v4-flash) <-- what to say next
```

No LLM decides whether she understood. The decision is deterministic code, so it can be tested, audited and
explained to a regulator. Design docs: [PRD](docs/PRD.md), [high-level design](docs/HLD.md),
[low-level design](docs/LLD.md), [roadmap](docs/ROADMAP.md). How it was built, including every bug:
[build log](docs/BUILD_LOG.md). How Wispr Flow was used: [Flow log](docs/FLOW_LOG.md).

## Honest limits

- Vendors already read loan terms aloud and record a "yes". What Samjho adds is evidence of what she could
  explain back at that moment: her own words, numbers checked in code, and only her gaps re-explained. We do not
  claim to be first at teach-back.
- New records add one millisecond to timestamps rounded to a whole second so browser downloads retain the same
  JSON number format. The seal detects edits to entries and summary fields. It does not
  prove the transcript is what she said (speech to text can mishear), and anyone who recomputes the whole chain can
  forge a self-consistent record, so in production the lender stores each seal on its side when it is made.
- Consent uses Hindi and English phrase rules. Unseen wording can still fool them. A callback or review can
  stay open alongside a clear yes. The record reports understanding and consent separately. Our testers so far were two friends and a volunteer playing borrowers, not real
  borrowers.
- The 171-answer borrower simulator ends with 13 automatic failures; none is a false pass or a wrongly sealed
  consent (they are safer outcomes than the script expected, and one deliberate re-ask), as
  `docs/BUILD_LOG.md` explains.
- In the browser the conversation is half duplex (she cannot interrupt), because a plain WebSocket has no echo
  cancellation and laptop speakers would feed the bot's voice back as hers.
- Two weekly samples and a typed demo statement. There is no lender connection or document import.

## Data and privacy

All loans and people in this repository are synthetic. Keys live only in `.env`, never in the code; the status
endpoint names a missing key but never returns a value (tested). No Aadhaar or account number is asked for or
stored.
Before sharing a tunnel, set `SAMJHO_REPLAY_DIR` to an empty folder and `RECORDING_ENABLED=false`, then restart.
Disabling recording alone leaves existing replays accessible to visitors.

## License

MIT
