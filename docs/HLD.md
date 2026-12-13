# Samjho high-level design

**Leela says yes three times. What does each yes mean?** The first lets Samjho explain a
fictional loan. The second confirms she is alone. She says no when asked about a separate
payment. Her third yes answers the loan decision question. Only this last reply can record
agreement to the terms. Even then staff may need to review a missed fact.
The lender still owns disclosure, formal acknowledgement, grievances and lending decisions.

[System boundary](#1-system-boundary) · [Screens](#2-screens-and-responsibilities) · [Conversation](#3-conversation-and-grading) · [Channels](#4-from-input-to-output) · [Review](#5-record-receipt-and-review) · [Privacy](#6-privacy-and-operational-limits)

See [one fictional call](ARCHITECTURE.md), [product requirements](PRD.md),
[user stories](USER_STORIES.md), [module contracts](LLD.md), [roadmap](ROADMAP.md)
and [issue log](../bugs.md).

## 1. System boundary

One FastAPI worker, a single running server process, serves HTML and JavaScript on port
7860 by default. HTTP carries typed requests. WebSockets keep connections open for speech
and live updates. The review queue lives in memory. There is no lender connection.

### Channels and rules

For live tests, follow the text or audio into the box. An operator can watch a phone call
on a separate connection. The arrows show the path into the session. The table also covers
responses and call setup. Dotted arrows mark optional transfers.

```mermaid
flowchart TD
    Web["Browser"] <-->|Text and events| API
    Web <-->|Mic audio| Voice
    Phone["Mobile phone"] <--> Carrier["Twilio"]
    Carrier <-->|Call audio| Voice
    subgraph Server["One FastAPI worker"]
        API["Routes and call controls"] -->|Typed reply| Session
        Voice["Pipecat"] -->|Transcript| Session
        Session["Session and grading rules"] --> Record["Sealed record"]
        Record --> Queue["Review in memory"]
    end
    Voice <-->|Speech| Speech["Sarvam"]
    Session -.->|Question| Topic["Gemini topic selection"]
    Queue -.->|Instruction| Disk["Encrypted instruction in SQLite"]
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef service fill:#ffda94,color:#202317,stroke:#bf792c
    class Session,Record core
    class Carrier,Speech,Topic service
```

| Boundary | What crosses it | What stays with Samjho |
|---|---|---|
| [Twilio](../app/phone.py) | The call desk requests a call to the mobile number. Twilio connects the phone audio stream. | The operator follows events through the watch hub. The browser that placed the call can request hang-up. |
| [Sarvam](../app/voice.py) | Caller audio goes for transcription. Reply text goes for speech synthesis. | Pipecat coordinates each turn. The selected session checks the transcript and chooses the next prompt. |
| [Gemini](../app/answer.py) | An eligible unfamiliar Hindi or English question and topic instructions. The question may include figures the caller said. | The app keeps the statement and renders a fixed answer for a valid topic. The model has no control over grades or decisions. |
| [Local storage](RECOVERY.md) | Optional SQLite stores encrypted review instructions. A separate opt-in recorder can save audio and timed events from live voice tests. | The queue works without either feature. Neither store restores a running session. |

[Practice modes](ARCHITECTURE.md#practice-stays-separate) have separate handlers.
The reply lab discards its synthetic sessions. The guide and [systematic investment plan (SIP) lab](SIP.md) never enter the decision
flow. The guide has 48 bundled synthetic MP3s keyed by language and a digest of the answer,
including the exercise comparing four and five due dates on one budget. Startup loads
synthetic examples into Review independently.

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
Speech moves the ridges. Each of five numbered checks colours its own band, with matching text
and symbols. The live UI compares the reported and expected amount. Rounded recall earns a
yellow “Almost” and a spoken correction even when it counts toward the score. Exact answers
are green, rechecks yellow and mismatches red. A private decision has no grade.
The cover print shrinks continuously as the first chapter comes into view. Reversing the
scroll brings it back. Scrolling starts no sound. In Conversation the borrower appears on the
right in rose and Samjho on the left in cyan. Names, symbols and positions remain readable
without colour.
The thumbprint is drawn from equations. It has no biometric input. Comparison pages use smaller SVG
accents. Reduced motion keeps the exercises usable without the animation.

## 3. Conversation and grading

[The session factory](../app/sessions.py) picks the language rules for all three channels.
The **state** identifies which question is open. In the Hindi and English path below,
teach-back means asking Leela to explain the terms in her own words. A missed fact can
lead to a shorter question. An unresolved fact can leave a review flag.

```mermaid
flowchart TD
    A["Permission to start"] -->|Yes| B["Explain the loan"]
    B -->|Teach-back or guided questions| C["Check five facts"]
    C -->|Gap| D["Ask or explain again"]
    D --> C
    C -->|Finished or flagged| E{"Alone?"}
    E -->|Yes| F["Ask about separate payments"]
    F -->|Repeat requested| E
    F -->|Answered| G["Ask for a decision"]
    E -->|Privacy uncertain| H["Skip and flag for review"]
    H --> I["Allow refusal or delay only"]
    G --> J["Close with the recorded outcome"]
    I --> J
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef choice fill:#ffda94,color:#202317,stroke:#bf792c
    class C,J core
    class E,G,I choice
```

**Early exits.** A decline or delay at the opening can end the exchange before teaching.
An explicit loan refusal during teaching or the private question can close it immediately.
A stop request can also end it. A detected drop can produce `incomplete` and a callback
flag. Process loss or expiry of an idle text session can leave no finished record.
See [the state table](LLD.md#4-session-protocol-and-decisions) for the detailed transitions.

| Question Leela is answering | What an accepted yes does | What still needs checking |
|---|---|---|
| May I start? | `consent` opens the explanation. | All five facts, privacy and choice. |
| Are you alone? | `alone` opens the private question. | Separate payments and choice. |
| Did someone ask for an additional payment? | `private` can raise `HOLD_REVIEW`. | A report requires confidential review and blocks agreement. |
| Do you agree to these terms? | Only `final_consent` can produce `given`. | Staff checks remain independent of the decision. |

- **Facts.** [The grader](../app/grade.py) assigns evidence to net cash, combined deductions, instalment, frequency
  and total. [The parser](../app/hi_numbers.py) handles digits, English, Hindi and mixed forms. The schedule must
  match throughout the term. A quoted base for a fraction or a total before additional interest is insufficient.
  [Amount tolerances](LLD.md#3-number-parsing-assignment-and-grading) allow some rounding. A conflicting or ambiguous amount can prompt
  a recheck. Each fact gets up to two explanations after an attempt. Unresolved facts or repeated
  filler can trigger a callback. The system measures immediate replies within those tolerances.
- **Questions.** Fixed answers come first. For some uncovered Hindi or English questions,
  `app/answer.py` can send the question to Gemini to select one of ten topics. A three-second
  timeout, unknown topic or unexpected format yields no answer from that route. Samjho renders
  the selected topic from the current statement. Topic selection can still be wrong. While checking a fact,
  the app can ask for help with up to two unfamiliar standalone questions without recognised
  numbers. Only code grades answers. Open questions can remain for lender review.
- **Privacy.** Repeating a sensitive question requires fresh confirmation that the caller is alone.
  A skipped private check leaves a callback flag and disables the closing recap. A report of
  speakerphone use or another listener at the decision can stop the exchange immediately.
- **Choice.** On the ordinary path a recap request reads the terms and asks again. Hindi and
  English also have a closing recap. Refusals, delays, questions, listening cues and reluctant
  replies have separate handling. Agreement requires a personal choice, a completed private
  check with no demand and no recognised unresolved charge or catch-up question.
- **Concerns.** The private check can recognise a demand for a specific amount even without
  the word “extra”. Demands and affordability concerns raise separate flags. A coaching report
  can block agreement from the opening onward. Short unresolved statements can also leave
  the check for a person. This can increase referrals. Unfamiliar wording can still be missed.
- **Malayalam beta.** `app/malayalam.py` and `app/ml_numbers.py` use a narrower vocabulary,
  one fact at a time, the same numerical judge and a separate decision policy. Only the two sample
  loans are supported. Unresolved facts, privacy problems, coaching, a report or an unknown question
  can end the check without consent. A bare affirmative at the last question is insufficient.
  This path uses no Gemini. Live speech quality requires separate validation.

## 4. From input to output

Browser speech and the phone share the same loan rules. Hindi speech has an extra check
for a weekly answer. A second prompt asks when the next payment falls after Monday,
so one misheard word cannot turn the schedule green on the first try. If the browser
loses microphone input, it can reconnect while keeping the open session and its facts.
A server disconnect still ends the session.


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

**When does a record need a person?** The receipt and Review both call
[`needs_review`](../app/records.py) on the finished record. These checks use the latest
grades. For example, ₹1,094 earns recall credit for a ₹1,095 payment even though the
screen keeps the amount yellow. The filing check counts that credit.

```mermaid
flowchart TD
    A{"Agreement recorded?"} -->|Yes| B{"All five earned recall credit?"}
    A -->|No| R["Needs a person"]
    B -->|No| R
    B -->|Yes| C{"Any case or open question?"}
    C -->|Yes| R
    C -->|No| D["Clear for filing"]
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef choice fill:#ffda94,color:#202317,stroke:#bf792c
    class D core
    class R choice
```

| Fictional English test | First → final | Choice | Review and suggested step |
|---|---|---|---|
| Leela corrects ₹50,000 in hand to ₹48,410. No other concern remains. | 4/5 → 5/5 | `given` | Clear. File the check. |
| She still says ₹50,000 after both explanations and later agrees after the private check. | 4/5 → 4/5 | `given` | Needs a person. Clarify the payout. |
| She cannot speak privately and replies yes after the skip. | 5/5 → 5/5 | `not_given` | Needs a person. The private check remains open. |
| She refuses and reports a separate payment demand. | 5/5 → 5/5 | `declined` | Needs a person. Protect the report and respect the refusal. |

These are illustrative paths through the rules. No row approves a loan or initiates contact.

1. **Record.** Each entry in the [event log](LLD.md#9-ledger-verification-and-receipts) contributes
   to a SHA-256 hash, a value calculated from that entry and the previous hash. The chain
   includes a copy of the final summary. The last hash is the seal.
   The stage can upload a disposable copy for verification. The offline record checker also
   recomputes the chain and compares both summaries. Editing a word breaks the existing seal.
   Anyone able to rewrite the whole file can recompute a consistent chain.
2. **Receipt.** At completion [the issuer](../app/receipts.py) can sign a compact summary using
   Ed25519, a digital signature scheme. It binds the mode, language, decision, both scores,
   review status at close and loan figures to the full record seal. Legacy receipts omit the
   review status. All receipts omit the transcript, identity and reasons for review.
   A verified yes may still have unresolved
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
- Sarvam processes speech. Twilio handles dialling and phone audio. The optional Google request
  includes the question and topic instructions. It omits the loan object. `app/voice_logging.py` suppresses provider diagnostics and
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
