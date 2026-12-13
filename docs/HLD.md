# Samjho high-level design

Samjho checks what a person can explain about a synthetic loan, then records the decision separately.
The lender still owns the disclosure, formal acknowledgement, grievance process and lending decision.
See the [architecture diagrams](ARCHITECTURE.md), [product requirements](PRD.md),
[user stories](USER_STORIES.md), [module contracts](LLD.md) and [roadmap](ROADMAP.md).
The [issue log](../bugs.md) tracks problems and fixes.

## 1. System boundary

One FastAPI worker serves HTML, JavaScript, HTTP and WebSocket routes on port 7860 by default.
The loan guide, story, reply lab and SIP lab stay separate from the live test queue. The borrower
can stop or decline even after answering all five checks correctly. The queue needs no database.
Optional [local recovery](RECOVERY.md) saves encrypted handoff instructions in SQLite. There is
no lender connection.

### Channels and rules

```mermaid
flowchart TD
    web["Stage or classic page"] --> http["FastAPI"]
    practice["Story, guide or lab"] --> http
    http -->|Browser mic| voice["Pipecat worker"]
    http -->|Start or follow a call| desk["Call desk and watch hub"]
    desk <--> twilio["Twilio"]
    twilio <--> phone["Indian mobile"]
    twilio <-->|Media stream| voice
    voice -->|Call events| desk
    voice <--> sarvam["Sarvam speech"]
    http -->|Typed| engine["Session factory"]
    voice -->|Transcript| engine
    http --> practiceAPI["Guide or challenge handler"]
    voice --> practiceAPI
    practiceAPI -->|Synthetic challenges| engine
    engine --> rules["Language-specific session"]
    rules --> grader["Number parser and fact checks"]
    rules -.-> gemini["Optional Gemini topic selection"]
    voice -.-> disk["Opt-in local recording"]
```

The diagram shows possible paths. The lab uses synthetic sessions and discards the records.
The guide never enters the decision flow. The payment month exercise asks about four and five due dates with the same fictional budget. Its 48 prerecorded synthetic MP3s are local assets keyed
by language and text digest. The queue also has a separate import of synthetic examples
at startup. The optional recording path is for consented demo recording outside guide mode.

## 2. Screens and responsibilities

| Screen | What runs | Boundary |
|---|---|---|
| `/` | Play two captioned guide chapters, then compare fixed text endings run through separate sessions. A summary can go to the receipt checker. | All inputs are fictional. No mic, personal data, provider keys or live review rows. Selecting an ending cannot issue a real loan. |
| `/classic` | Classic landing and test interface with typing, browser mic, phone and local playback when available. The WebGL print has an SVG fallback. | Its animations load third-party scripts. Use the stage for a locally served presentation. |
| `/stage` | Live test by typing, mic or phone. Focus view projects the current exchange and five checks. Exit for the detailed first and latest checks. Both views can open a receipt. | Masking helps during projection. The operator still receives session events and can download a sensitive record. Use synthetic input only. |
| `/guide` | Compare weekly budgets and explore dated payments across two adjacent months. Ask about deductions, cost, timing or a missed payment. Play available synthetic explanations at normal or slower speed, or use the mic for a live question. | Fixed answers only. No underwriting, loan decision, signed receipt or queue entry. |
| `/invest` | Run a monthly SIP against two invented fund prices, simulate a final 20% drop, check a monthly budget with four or five instalments and answer two questions. | English, Hindi or Malayalam beta, by text or browser mic. No fund selection, market feed, orders, advice, recording, receipts or review rows. |
| `/lab` | Replay a successful five-fact check twice. Compare an affirmative reference with a chosen last reply and optionally one follow-up. | Synthetic and independent of the stage. Typed trials need the app server but no provider key. Mic trials use Sarvam. A second reply runs only while the engine is waiting. |
| `/proof` | Check a receipt from this tab or a JSON file with Web Crypto. After verification, compare a reported instalment exactly over the signed term in the browser. A disposable edit also shows how the hash of the signed message changed. | File contents stay in this browser. A server public key is required for this check. |
| `/lender` | Review first and final grades, separate decisions and case flags. Verify stored records, print a summary and inspect aggregated first misses. | Session summaries have masked contact information. Aggregate counts omit speech and identity. No case is assigned or sent. |

The story opening and conversation share a violet fingerprint animation with an SVG fallback.
It responds to speech levels. Each of the five checks colours its own band, with matching text
and symbols. The live UI compares the reported and expected amount. Rounded recall earns a
yellow “Almost” and a spoken correction even when it counts toward the score. Exact answers
are green, rechecks yellow and mismatches red. A private decision has no grade.
The landing page scrolls through three chapters after its cover. Scrolling starts no sound.
The thumbprint is drawn from equations. It has no biometric input. Comparison pages use smaller SVG
accents. Reduced motion keeps the exercises usable without the animation.

## 3. Conversation and grading

`app/sessions.py` selects the implementation for typed, browser and phone tests. Channel code
transcribes or transports text. Rules receive a loan, the current state and a reply. The rules
determine the grade, next question and outcome. A language model cannot set a grade or decision.

```mermaid
stateDiagram-v2
    [*] --> consent
    consent --> explain: permission to begin
    consent --> done: decline, later or unclear
    explain --> teachback: ready or detailed reply
    explain --> check: break into shorter questions
    teachback --> check: grade stated facts
    check --> check: prompt or re-explain and retry
    check --> alone: checks complete or marked for review
    alone --> private: safe to ask
    alone --> final_consent: skip and flag callback
    private --> alone: repeat requires privacy check
    private --> done: explicit loan refusal
    private --> final_consent: keep any review flags
    final_consent --> final_consent: question, recap or recheck
    final_consent --> done: record decision or no clear consent
    done --> [*]
```

This diagram covers `app/flow.py` for Hindi and English. The opening `consent` asks permission
to start. Only `final_consent` can record agreement to the terms. A refusal can arrive earlier.
A stop request or abandonment can also end a session. A dropped active session can produce
`incomplete` and a callback. Losing the process or expiring an idle text session can leave no
finished record.

- **Facts.** `app/grade.py` assigns amounts to net cash, combined deductions, instalment, frequency
  and total. `app/hi_numbers.py` handles digits, English, Hindi and mixed forms. The schedule must
  match throughout the term. A quoted base for a fraction or a total before additional interest is insufficient. Amount tolerances are in `app/loan.py`. A conflicting or ambiguous amount can prompt
  a recheck. Each fact gets up to two explanations after an attempt. Unresolved facts or repeated
  filler can trigger a callback. The system measures immediate replies within those tolerances.
- **Questions.** Fixed answers come first. For some uncovered Hindi or English questions,
  `app/answer.py` can send the question to Gemini to select one of eight topics. A three-second
  timeout, unknown topic or unexpected format yields no answer from that route. Samjho renders
  the selected topic from the current statement. Topic selection can still be wrong. Direct fact checks use fixed replies. Open questions can remain for lender review.
- **Choice.** The private question follows an alone check. A skipped check can leave a callback.
  The private check recognises some amount-specific demands even without the word “extra”.
  Recognised extra-money demands and affordability concerns create independent flags. The final
  question accepts a standalone request for a recap of the active loan. It reads the terms and asks
  again. Hindi and English also have a closing recap on ordinary final decisions. A privacy skip disables this recap. A recognised
  refusal, delay, question, listening cue, coached or reluctant reply has its own handling.
  A recognised coaching report can block agreement from the opening onward. Short unresolved statements can also leave the check for a person. This can increase referrals.
  A positive record requires a personal choice, a completed private check with no demand
  and no recognised unresolved charge or catch-up question. At the decision a report of speakerphone use or another listener can stop the exchange without a spoken recap. Repeating a sensitive prompt requires a new
  privacy confirmation. Unfamiliar wording can still be misclassified.
- **Malayalam beta.** `app/malayalam.py` and `app/ml_numbers.py` use a narrower vocabulary,
  one fact at a time, the same numerical judge and a separate decision policy. Only the two sample
  loans are supported. Unresolved facts, privacy problems, coaching, a report or an unknown question
  can end the check without consent. A bare affirmative at the last question is insufficient.
  This path uses no Gemini. Live speech quality requires separate validation.

## 4. From input to output

| Input | Path and controls |
|---|---|
| Loan | Two synthetic weekly examples work across all three channels. The checked statement form supports Hindi and English typing and phone calls. `app/loans.py` stores up to 50 accepted statements in memory. A token selects the checked fields. Unsupported or inconsistent terms get reasons before use. The check neither authenticates a lender document nor recalculates APR. |
| Typed reply | The server checks a signed viewer cookie and session ID, serialises turns for that session and passes the entire accepted reply to `hear`. An input over 500 characters is rejected. No speech key is needed. |
| Browser mic | `web/voice.js` and an AudioWorklet send 16 kHz mono PCM to `/ws/browser`. To control echo, the browser sends silence while waiting for audio, during playback and for a short tail. Speech during these periods can be lost. The guide, reply lab and SIP lab have separate handlers selected by `guide=1`, `lab=1` or `invest=1`. |
| Phone | `app/phone.py` checks readiness, permission, number, access code when configured, and call limits. Twilio connects an 8 kHz stream using a one-time token bound to the call. A watch ID and original viewer cookie allow following or ending that call. The requesting browser receives events separately from Twilio audio. |
| Examples | Nine synthetic scenarios support the Hindi and English presentation. Malayalam has a separate walkthrough. Scripted examples use fixed answers and run without provider keys. The review queue seeds the nine standard examples independently. |

In Hindi and English, an explicit loan refusal can end teaching early. One-at-a-time
recall is available by voice. A new incorrect amount or schedule can reopen a previous
green check. The original answer remains in the record. No classifier covers every phrase.

The opt-in Stage device rehearsal counts attempts by language and channel, including
failed starts. It keeps aggregate counts in tab storage. Human marks are separate from
received records and exclude typed and scripted examples.

On the phone, a prompt waiting for playback cannot establish a yes. An early ambiguous
negative may belong to the preceding question. The worker asks again and preserves an
explicit loan refusal. A missing audio start or failed write can end the session safely.
Transport events cannot prove the handset played a prompt.

The audio worker uses Pipecat, Sarvam STT, turn detection, a `Brain` processor and Sarvam TTS.
A worker thread handles the reply. If an interruption cancels delivery of a private question, the worker discards stale speech. It can recheck privacy or deliver a completed outcome once. Phone callers can interrupt noncritical speech. Recognised
amount read-outs mute input. After 12 seconds of phone silence the worker can prompt twice.

`app/voice_failure.py` discards the next transcript and requests another turn on a transient
provider failure. A serious error or three errors within five seconds can close the worker. It
blocks new turns, attempts to finish any incomplete check, sends a failure notice if possible
and cancels the worker. Either delivery can fail on a broken channel. Guide mode just ends.
Browser voice and phone require configured services and are not interchangeable with the no-key examples.

## 5. Record, receipt and review

```mermaid
flowchart TD
    record["SHA-256 ledger and sealed summary"] --> signing["Ed25519 receipt if available"]
    record -->|Live test| queue["Process-local review queue"]
    signing --> proof["Browser verifies signature"]
    proof -->|Valid| quote["Compare weekly quote locally"]
    queue --> review["Scoped summaries and counts"]
    queue --> rehearsal["Read-only staff decision check"]
    queue -.-> local["Optional encrypted handoff"]
    local -.->|Match full seal| rehearsal
```

1. **Record.** Each session appends events to a SHA-256 chain including a copy of the final summary.
   The stage can upload a disposable copy for verification. The offline record checker also
   recomputes the chain and compares both summaries. Editing a word breaks the existing seal.
   Anyone able to rewrite the whole file can recompute a consistent chain.
2. **Receipt.** At completion `app/receipts.py` can sign a compact summary using Ed25519.
   It binds the mode, language, decision, both scores, review need at close and loan figures to the full record seal. The issuer and queue use the same rule. Legacy receipts omit the review status.
   It omits the transcript, identity and reasons for review. A verified yes may still have unresolved
   questions or non-grievance follow-up. A signature establishes what the issuer signed under a trusted key.
   It cannot establish identity, transcription accuracy, an unpressured choice or legal consent.
3. **Trust.** The server generates a temporary key per process unless configured. Retain the
   public key independently to verify after rotation. A bad configuration can disable signing.
   A missing signature or unsupported browser leaves the record checker available. The offline
   receipt checker can verify the signature and optionally match the full record.
4. **Review.** `app/records.py` keeps at most 500 copies including startup examples. Only a
   `given` decision with all five green, no case flags and no pending questions is marked Clear.
   Every other outcome needs a person. This status cannot authorise a loan or a call.
   `app/insights.py` uses the same visibility policy, separates synthetic and live tests and
   ranks facts by first misses. It distinguishes corrections after re-explanation from other
   corrections. This is a way to test wording on small samples, independent of acceptance.
5. **Next step.** A review exercise verifies the selected record before matching a proposed
   action. A confidential report takes priority even when the borrower declined. Redial and
   approval never match. If storage was enabled for that record, the encrypted instruction
   must match too. A storage failure blocks the exercise without changing the signed decision.

Two browser exercises leave these records unchanged. The receipt checker multiplies a reported
weekly amount by the signed number of weeks and compares the result with the signed total.
It uses exact rupees even when the spoken recall check allowed rounding. The review screen can
open a sample A wording comparison using fixed scripts from `GET /api/wording` and local MP3s.
Random assignment, facilitator counts and cost calculations run in the tab. The experiment
measures immediate recall and has no access to a participant's spoken answer.

## 6. Privacy and operational limits

The hosted service terminates TLS at Railway. A connection that reaches the worker over HTTP
or WebSocket on the configured public domain represents an HTTPS browser page. The viewer
cookie and browser origin check use that same external scheme. Local development retains its
actual scheme. The [deployment check](TESTING.md#check-the-public-build) verifies a browser
write and a resulting receipt in addition to static files.

- `app/privacy.py` sets API responses to no-store, limits request sizes and checks supplied origins
  for HTTP writes and browser sockets. A signed, HttpOnly, SameSite Strict viewer cookie scopes
  typed turns and call controls. It identifies a browser session. Anyone sharing that browser
  may share its access.
- Without a judge code each viewer can review their own tests plus the synthetic examples. With
  a code the reviewer must supply it on every queue, insight and stored-verification request.
  The code also gates placing calls and checking typed statements. Use the page controls. Keep
  access codes out of URLs and clear tab storage on shared equipment.
- The stage hides the private answer and masks recognised mobile numbers. Hindi and English
  records and live event streams can still contain the original text. Malayalam masks private
  replies and matched reports in text. Masking does not redact audio. Keep sensitive inputs out
  of the demo, including the classic page, downloads and projected screens.
- Sarvam processes speech. Twilio handles dialling and phone audio. Google may receive a question
  with loan facts on an enabled path. `app/voice_logging.py` suppresses provider diagnostics and
  filters client details, query strings and voice exception traces in selected loggers.
  External services, proxy logs, browser storage and operator exports need separate controls.
- Replay saving requires the recording switch and explicit permission. Reading requires direct
  loopback access and a separate demo directory outside the default private replay tree.
  The default folder and its descendants are ineligible. A recording can be saved without being
  available for playback. Use only deliberately prepared synthetic examples.
- A restart clears the queue, sessions, viewer signing secret, loan tokens, watch channels and limit
  counters. The optional recovery database can retain up to 500 encrypted instructions. It
  cannot repopulate the queue. Optional recordings have a separate lifecycle. The Docker build excludes
  session subdirectories under `replays/`. One worker is required for consistent in-memory state.
- Run without keys for typing, guide text, the lab and examples. A microphone permission problem,
  unavailable vendor, failed phone connection or unknown watch ID needs a fresh attempt or a
  typed fallback. No automatic handoff to a real lender exists. Historical test calls are documented
  in [BUILD_LOG.md](BUILD_LOG.md). They do not establish reliability for every V2 path.
