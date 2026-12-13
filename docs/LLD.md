# Samjho low-level design

**V2, 13 December 2026.** When Leela says “₹48,410”, the current question matters. The
same amount can be right for cash and wrong for total repayment. Follow that number from
[the statement](#2-statement-selection-and-eligibility) through [grading](#3-number-parsing-assignment-and-grading),
[a correction](#how-a-recheck-works) and [the sealed record](#9-ledger-verification-and-receipts).

| If you are working on | Start here |
|---|---|
| Conversation rules | [Components](#1-components) · [Session states](#4-session-protocol-and-decisions) · [Answers](#answers) · [Malayalam beta](#malayalam-beta) |
| Screens and transports | [Practice](#5-independent-practice-and-demonstrations) · [HTTP and events](#6-http-browser-scope-and-live-events) · [Speech](#7-speech-worker-and-failure-handling) · [Phone](#8-phone-access-and-limits) |
| Evidence and privacy | [Records and receipts](#9-ledger-verification-and-receipts) · [Review](#10-review-and-improvements) · [Recording](#11-recording-playback-and-privacy) · [Checks](#12-verification-and-limits-of-evidence) |

See the [architecture](ARCHITECTURE.md), [high-level design](HLD.md), [user stories](USER_STORIES.md)
and [issue log](../bugs.md). The app runs in one process. Session IDs, loan tokens, call state,
limits, viewer secrets, queue entries and temporary signing keys are local to that process.

## 1. Components

| Area | Files | Responsibility |
|---|---|---|
| HTTP and sockets | `app/main.py`, `app/privacy.py`, `app/config.py` | Routes, request bounds, browser scope, service readiness |
| Terms | `app/loan.py`, `app/loans.py` | Frozen loans, arithmetic, accepted products, tokens and canonical statement hash |
| Understanding | `app/grade.py`, `app/hi_numbers.py`, `app/ml_numbers.py` | Parse amounts and schedules, assign evidence and judge facts |
| Session | `app/sessions.py`, `app/flow.py`, `app/malayalam.py` | Select the language path, maintain state, handle safety checks and final choice |
| Answers | `app/lines.py`, `app/numwords.py`, `app/answer.py`, `app/guide.py` | Spoken terms, fixed answers, optional question help and practice |
| Synthetic demonstrations | `app/examples.py`, `app/seed_scenarios.json`, `app/challenge.py` | Scripted turns and paired decision trials |
| Speech and calls | `app/voice.py`, `app/browser_serializer.py`, `app/voice_failure.py`, `app/voice_logging.py`, `app/phone.py`, `app/limits.py` | Audio, error handling, event delivery and bounded dialling |
| Evidence | `app/record.py`, `app/receipts.py`, `app/recording.py` | Event ledger, signature and separately authorised replay files |
| Review | `app/records.py`, `app/insights.py`, `app/recovery.py` | In-memory record copies, scoped summaries, per-fact counts and optional recovery of encrypted instructions |
| SIP lab | `app/invest.py`, `app/invest_ml.py`, `app/sip_math.py`, `web/invest.js`, `web/invest-i18n.js`, `web/sip-chart.js` | Separate practice commands, exact purchase arithmetic and an interactive chart |
| Practice | `app/payment_month.py`, `app/wording.py`, `web/calendar.js`, `web/pilot.js` | Payment questions, dated budgets and two wordings per fact |
| Browser checks | `web/rehearsal.js`, `web/proof.js` | Device attempt counts, receipt verification and exact weekly comparisons |
| Web | `web/` | Illustrated story at `/`, classic page at `/classic` and separate stage, guide, reply lab, SIP lab, proof and lender screens. Shared scripts include `desk.js` and `voice.js`. |
| Verification | `scripts/verify_record.py`, `scripts/verify_receipt.py`, `eval/`, `tests/` | Offline checks, labelled phrases and automated tests |

## 2. Statement selection and eligibility

The Key Fact Statement (KFS) supplies the terms. [`Loan`](../app/loan.py) carries the ID,
lender, sanctioned amount (the amount offered), processing fee, insurance, instalment, frequency,
count, total repayable, stated annual percentage rate (APR), grievance details, optional insurance cover and metadata.
`deductions = processing_fee + insurance` and `cash_in_hand = sanctioned - deductions`.
The guide also shows `total_repayable - cash_in_hand`, which already includes the deductions.

| Statement field | Sample A | Sample B |
|---|---:|---:|
| Loan ID | `SAMPLE-JLG-50000` | `SAMPLE-JLG-30000` |
| Sanctioned | ₹50,000 | ₹30,000 |
| Fee + insurance | ₹1,000 + ₹590 | ₹600 + ₹400 |
| Cash in hand | ₹48,410 | ₹29,000 |
| Weekly payment × weeks | ₹1,095 × 52 | ₹685 × 50 |
| Total repaid | ₹56,940 | ₹34,250 |
| Total above cash | ₹8,530 | ₹5,250 |
| Stated APR | 32.8% | 35% |

`GET /api/loans` returns the public fields of both samples. Omitting the selection starts the first
loan. A sample ID works for typed, browser mic and phone sessions in Hindi, English and Malayalam.
Scripted demonstrations have their own fixed input. Browser mic and guide reject custom loan tokens.

`POST /api/kfs/check` accepts a synthetic statement up to 16,384 bytes. Input fields are
`loan_id`, `lender`, `sanctioned`, `processing_fee`, `insurance`, `net_disbursed`, `instalment`,
`frequency`, `instalments`, `total_repayable` and `apr_percent`. Supply `k` in the body when a judge
code is configured. `loans.from_fields` checks names, digit grouping and types. `loan.check` applies
the following rules.

1. Use positive whole amounts and counts up to eight digits. The payout plus deductions must equal
   the sanctioned amount. Equal payments must sum to the stated total. APR must be above 0 and at
   most 100. The server does not recalculate it or authenticate a document.
2. Accept only 48 to 56 weekly payments with repayment above net cash. Small last-payment differences
   are outside the engine's scope. Deductions may be at most 20% and must put the full amount
   outside the green cash tolerance.
3. Require distinct spoken amounts. Each pair of graded amounts must differ by more than 5% of the
   smaller. The grader must recognise each expected value in digits, Hindi words and English words.
4. Return `ok: false`, a headline and reasons for arithmetic or capability failures. A valid result
   contains `ok: true`, a random `loan` token, public `facts` and `kfs_sha256`. The in-memory
   registry evicts the oldest of 50 tokens. Tokens are opaque selectors. Keep inputs synthetic.
5. A typed start or phone call may use this token in Hindi or English. An unknown selection returns
   404 and an unsupported Malayalam selection returns 422. The call desk retains the selected loan
   while ringing. The first ledger entry for the second or a typed loan includes its source,
   statement fields and SHA-256 digest. APR is text to survive JSON round trips. Hindi and English
   retain the original ID-only reference for the first sample. Malayalam records the fields and
   digest for both samples.

## 3. Number parsing, assignment and grading

**What does Leela's number refer to?** [Parsing](../app/hi_numbers.py) reads the value.
[`assign`](../app/grade.py) uses nearby words and the current question to name the fact.
`judge` then compares the evidence with that fact on the selected statement.

```mermaid
flowchart TD
    A["I get 48410 in hand"] --> B["Read 48410"]
    C["I repay 48410"] --> D["Read 48410"]
    B -->|in hand| E["Cash expected 48410"]
    D -->|repay| F["Total expected 56940"]
    E --> G["Exact match, green"]
    F --> H["About 15% short, red"]
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef choice fill:#ffda94,color:#202317,stroke:#bf792c
    class G core
    class H choice
```

These are two separate English replies on sample A. An explicit repayment cue keeps the
second amount attached to total even though it matches the cash figure exactly.
See [context tests](../tests/test_fact_context.py) and [amount checks](../tests/test_amount_safety.py).

The teaching order in `FACTS` is `cash_in_hand`, `deductions`, `instalment`, `frequency` and
`total`. `truth(loan, fact)` maps the last key to `total_repayable`. The number of weeks and
APR are outside the five checks.

### Hindi, English and mixed speech

`hi_numbers.parse_numbers` handles digits including Devanagari, English number words, Hindi in
two scripts and spelling variants. A whole English token that exactly joins a tens word and a
unit from one to nine, such as `fiftyseven`, yields the same two tokens as separate words.
The original source positions and alternative readings survive. `normalize` keeps offsets stable. A `ParsedNumber` retains
`value`, `raw`, `start`, `end`, `confident` and `alternatives`. The parser composes units,
hundreds and descending multipliers such as thousand, lakh and crore. It recognises fractional
forms including saade, sava, paune, dedh and dhai. Weak words require context. It evaluates known
confusions such as fifteen/fifty and pachaas/pachpan with the alternative word. This list cannot
cover every recognition error.

`parse_frequency` recognises weekly, monthly, fortnightly, daily and multiple payments per week.
Every other week and twice per week fail the weekly check. Ambiguous or negated periods
can require clarification. An explicit week count or clearly inconsistent month or year term
can disqualify a weekly answer. Duration only checks for contradictions. The parser considers
negations and stronger repeated-period cues. `parse_count` and `parse_duration` separate payment
counts and durations. A number of weeks alone need not establish a schedule.

### `grade.assign(text, loan, target=None)`

`target` names the fact Samjho just asked about. During free recall it is `None`.
The keyword-only flag `monday_recheck` defaults to `True`. The first guided schedule
question passes `False` to distinguish it from the later Monday example.

1. Normalise supported digit runs and speech fragments. Drop amount candidates that are counts or
   contextually excluded. Join a round thousand or hundred and its remainder across a short pause
   when `_join_split_amounts` matches. A comma can mark two separate numbers.
2. Find the nearest cue within 32 characters inside the clause. Cash, deductions, instalment and
   total have separate vocabularies. Correction, negation, echoed words, conflicting alternatives
   and sanctioned-amount context affect which evidence survives.
3. A single uncued response can answer an amount target. Otherwise `_closest_by_size` can infer
   a nearby fact when the relative gap is below 45%. This selects a candidate for judging.
   A much smaller tolerance determines credit. Explicit cues can replace a size guess.
   Surrounding words filter fractions, other borrowers' figures and totals stated before
   extra costs. Explicitly itemised amounts can still be added. A number negated immediately
   before or after it is excluded. An explicit repayment amount cannot earn cash credit by size.
   A narrow exception accepts a bare amount followed by the Hindi instalment word at the total prompt. Two
   unlabelled guesses alone do not establish both facts. Conflicts can trigger confirmation.
4. Sum recognised deduction parts. Each candidate must be at most 20% of the sanctioned amount.
   Track the number of parts and their quoted
   fragments. Recognised claims of no deductions or full cash can also be assessed.
5. During another amount question require a strong schedule cue. A frequency target also accepts
   supported descriptions of the next due date. A correction can replace an earlier schedule. A switch between weekly and monthly during the term cannot count as a fixed weekly schedule.

`Evidence` carries the parsed value, quote, confidence, alternatives, assignment by size, number
of parts and a conflict flag. `grade` returns a `Verdict` per assigned fact plus a grey verdict
if the requested fact is missing. Evidence fragments can be normalised or joined. The session
separately records heard text subject to language-specific masking.

### `grade.judge(loan, fact, ev)`

For amounts use `abs(said - truth) / truth`. Green and amber limits are inclusive. Beyond the
amber limit the ordinary result is red. These are chosen demo tolerances.
Green in this table is the internal recall grade. In Hindi, English and Malayalam beta,
an accepted but different amount triggers “Almost correct” and the exact statement amount.
The browser shows that fact in yellow with an ≈ symbol on stage, even for a one-rupee gap.
A separate yellow question mark flags a recheck. Full green means exact in the UI.
The first grade and signed amount are unchanged. A short
reply naming next Monday can establish a weekly schedule after the explicit Monday recheck.
A different weekday, a contradiction or a question cannot supply this evidence.

| Fact | First sample | Green gap | Amber gap | Example |
|---|---:|---:|---:|---|
| Cash | 48,410 | 1% | 3% | 48,000 green, 47,000 amber, 50,000 red |
| Deductions | 1,590 | 2% | 40% | 1,600 green, 1,500 amber |
| Instalment | 1,095 | 1% | 12% | 1,100 green, 1,052 amber |
| Frequency | weekly | exact | none | monthly red |
| Total | 56,940 | 1% | 8% | 55,000 amber, 50,000 red as unambiguous digits |

- Missing evidence is grey. A frequency mismatch is red. An amount conflict is amber.
- After the green check, an isolated fee or insurance value counts as only one deduction and
  receives amber. A known alternative that changes the grade also yields amber.
- The session may subsequently mark a fact `unclear`. A missing first check is `not asked`,
  distinct from a recorded grey check. The final score counts green facts only.

For instance, ₹1,100 is ₹5 above the weekly amount. The relative gap is about 0.46%,
within the 1% allowance. The session gives credit and reads ₹1,095 back. If Leela says
`1095 or maybe 1200` at that question, the conflicting amounts yield amber even though
the first number matches. [Spoken precision tests](../tests/test_spoken_precision.py)

## 4. Session protocol and decisions

`make_session(loan=SAMPLE_LOAN, lang="hi", recording=False, *, synthetic=False)` selects
`Session` or `MalayalamSession`. Each implements `start`, `hear`, `nudge` and `abandon` and
returns ordered events. A finished session ignores later replies. Synthetic sessions skip live
queue insertion and provider answers.

### Hindi and English

| State | Transition |
|---|---|
| `consent` | Start permission moves to `explain`. An initial refusal ends `not_started`. A request to call later can end `later` with `CALLBACK`. |
| `explain` | Present selected terms. Answer up to five counted questions before progressing. A third request to repeat can start one-by-one checks. Detailed early teach-back can go directly to grading. |
| `teachback` | Allow up to two help turns, then check mentioned facts and move to `check`. A recognised coached answer gets a request for the person's own words. |
| `check` | Ask about an unmentioned fact. Re-explain a miss and recheck in a different form, at most twice per fact. Another fact can improve on the same reply. Leave unresolved checks for follow-up. |
| `alone` | If alone, enter `private`. Someone nearby, a delay request or repeated uncertainty can skip the private question and flag `CALLBACK`. |
| `private` | A recognised demand flags `HOLD_REVIEW` before the engine handles a refusal or stop in the same reply. A repeat request returns to `alone`. Otherwise a clear answer advances to the separate decision. |
| `final_consent` | Decide, answer a question, read the terms again or recheck a hesitant reply. The usual `_decide` path logs the decision and says a closing recap. |
| `done` | Append the summary and end marker, attempt a receipt, prepare a record event and attempt queue insertion for a live test. |

### How a recheck works

[`Session._next`](../app/flow.py) scans in teaching order after grading a reply. It skips
green, exhausted (`unclear`) and unanswered facts. For the **first remaining fact**, a
probe asks a new question. A repair explains a gap and asks for another answer.

```mermaid
flowchart TD
    A{"Any fact left to check?"} -->|No| B["Ask about privacy"]
    A -->|Yes| C{"Missing and never probed?"}
    C -->|Yes| D["Ask once without using a repair"]
    C -->|No| E{"Fewer than two repairs?"}
    E -->|Yes| F["Count a repair and explain again"]
    D --> G["Wait for the next reply"]
    F --> G
    E -->|No| H["Mark unclear and flag review"]
    H -->|Skip that fact| A
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef choice fill:#ffda94,color:#202317,stroke:#bf792c
    class B,G core
    class H choice
```

**Trace a correction.** On sample A in English, start with `Yes` and `Next`. Then use
`I get 50000 in hand, 1590 deducted, 1095 every week, total 56940`.

| Point in the session | Cash verdict | State after the turn | What the caller hears |
|---|---|---|---|
| First recall | `red`, ₹50,000 | `check` with `target=cash_in_hand` and `rounds["cash_in_hand"]=1` | Why the payout is lower, then a new cash question. |
| Leela replies `48410` | `green`, ₹48,410 | `alone` with `target=None` | Acknowledgement and the privacy question. |
| Later at close | First `red`, latest `green` | `done` | The outcome depends on the later replies. |

The score moves from **4/5 to 5/5**. [`_fact`](../app/flow.py) keeps the first status and
replaces the current verdict. The repair count stays at one. A later contradiction during
another fact check can reopen a green result without resetting its budget.
See [changed-answer tests](../tests/test_changed_answer.py).

Three consecutive filler replies during `check` can skip a fact with a callback without
consuming repair rounds. Three unusable replies in a bounded yes/no step can end the
check or skip a private question. A recognised stop can finish
as `stopped`. `abandon` can seal an interrupted active session as `incomplete` with a callback.
An expired session or process loss can leave no record.

### Privacy and the final choice

A Hindi request for English amounts changes the spoken numbers. Repetition and assistance are
separate from a decision. Strong demands for extra money and affordability concerns can raise a
case outside the private step. A hold is confidential follow-up advice. No routing is performed.

At the final question, a standalone `guide.recap_request` logs `terms_read_back` and reads
`guide.summary(self.loan)` before asking again. The pending choice is unchanged. The remaining
decision rules use `consent_answer` plus context checks.

- Time or family requests can give `deferred` with `CALLBACK`. A recognised inability to repay
  can give `deferred` with `AFFORDABILITY_REVIEW`.
- Questions that need answers keep the choice open. Recognised refusal gives `declined`.
  A listening cue can cause `listening_not_consent` and another question.
- A recognised coaching report at the final question raises a callback flag immediately.
  The next reply may refuse or defer. It cannot become agreement, even if it is a clear yes.
  No recap plays after the report. Some urgent privacy or force reports stop immediately.
  A refusal alongside an affordability concern preserves both the refusal and review flag.
- At the final decision an unresolved answer, including a short one, can withhold a later yes.
  Known listening cues, simple hesitations and questions take separate paths. A statement
  the explanation handler cannot classify can also leave a concern open. The rules can
  over-refer, miss a negation or misunderstand an unfamiliar phrase.
- An early report of pressure, an unofficial payment or a threat can survive later denials.
  An explicit refusal during teaching can end the session. In guided recall, a new red or
  amber verdict replaces a previous green and reopens the fact within its remaining repair
  budget. The first answer is preserved. Exhausted attempts stay closed.
- The private question can recognise an intermediary asking for a specific amount, including
  number words. The same report detector also runs outside this question. Check the object
  of the request and look for a separate report alongside an ordinary payment or denial.
  A bare number, a question about a hypothetical fee or a count of documents alone does
  not establish a demand. The examples test known phrases. Novel phrasing can still fail.
- In Hindi and English, a detected demand or missing private answer prevents `given`.
  A recognised open question about unpriced payment charges has the same effect. Keep the
  actual words in the restricted record, append `agreement_withheld` and issue `not_given`.
  A refusal or request for time keeps its own outcome. The receipt does not reveal the reason.
- A repeat request at the private step returns to the alone check. A disclosed loss of privacy
  skips that question. After a skip or interruption the final prompt offers refusal or
  postponement only. Even a request to repeat the terms cannot read them back here.
  A recognised wrong recipient ends the session without a recap.
  Silence prompts refer to the pending task so answering a presence check cannot decide it.
- `given` can coexist with missed numerical checks, other questions or a review flag.
  `records.needs_review` supplies the queue status and the schema 2 receipt bit. Only
  `given` plus five green checks, no case and no pending question earns Clear.
  A refusal alone sets `review_needed` to true. The bit cannot identify a private report.

### Answers

[`app/answer.py`](../app/answer.py) tries fixed intents first. It covers the selected statement, including the
insurance cost and stated cover where available. Multiplication questions can compare total
payments with both sanction and cash received. [`app/payment.py`](../app/payment.py)
recognises missing fees and catch-up terms across the guide, Hindi and English, including
turns without a question mark. The session keeps such a question for human review and
withholds agreement.

For some uncovered questions during explanation,
teach-back help or the decision, an enabled Hindi or English session can send the current
question to Gemini. The prompt lists topic labels and omits the loan object. A four-thread pool
bounds parallel requests. The caller waits at most three seconds. `_selected_answer` accepts
one JSON key named `topic` and one recognised value. The ten options cover cash, payments,
duration, repayment total, processing fee, insurance, yearly cost, deductions, why interest exists
and the two ways of comparing borrowing costs. Duplicate or
extra keys, free text and unknown labels fail closed. Only a fixed application query is resolved
against the selected loan. The model can pick the wrong topic. Its words and amounts never
become the answer. During a fact check, up to two otherwise unmatched standalone
questions can use the topic selector. The new path skips synthetic sessions, flagged payment
reports, recognised numbers, possible graded facts and obvious private markers. Questions
outside the supported topics can remain open. An explicit cost question can contain a
number. The session answers it and repeats the prompt without grading that number.

### Malayalam beta

`app/malayalam.py` and `app/ml_numbers.py` support the two built-in loans. They use fixed lines,
a smaller number vocabulary and a targeted question for each fact. A digit thousand may
carry the Malayalam joining syllable before a one to three digit remainder. A full stop without
that syllable cannot join two digit amounts. The same numerical judge and
record format apply. A standalone recap repeats the active terms. A bare yes is insufficient at
the final question. Privacy concerns, detected coaching, extra-money reports, unresolved checks
or an unanswered question can finish without consent. Private answers and matched reports can be
redacted in text, while raw audio remains sensitive. The Hindi question fallback and free-form
multi-fact parser do not run here. The walkthrough tests the scripted path only.

## 5. Independent practice and demonstrations

| Endpoint | Contract |
|---|---|
| `GET /invest` | SIP practice page. Optional `lang=hi` or `lang=ml` selects Hindi or Malayalam beta. |
| `POST /api/invest` | Strict JSON. Optional `lang` (en, hi, ml), integer `amount` (100 to 10,000), integer `budget` (0 to 50,000), boolean `shock`, `quiz` (risk, units or null) and `question` up to 300 characters. Returns `invest` and `say` events. |
| `GET /api/wording` | Public sample A only. Two fixed scripts per fact per language (English and Hindi) with the URL of each available generated clip. No records or incoming data. |
| `GET /api/guide` | `examples` with both loans, including fee, insurance, stated APR and total above cash. |
| `POST /api/guide` | `lang`, sample `loan` and a nonblank `question` of 1 to 300 characters. A fresh `Guide` returns `guide` and `say` events plus an optional `audio` URL. |
| `GET /api/example/{name}` | Scripted `turns` labelled `SYNTHETIC`. Nine scenarios for Hindi or English. For Malayalam use `GET /api/example/malayalam?lang=ml`. |
| `POST /api/challenge/story` | Only `lang` and `ending` (`agree`, `pressure`, `decline`, `later`). Reject extra fields. Return a fixed line, optional lead, score, decision, flags and an optional synthetic receipt. |
| `POST /api/challenge` | `lang` in `hi`, `en` or `ml` and `replies` with one or two nonblank strings of 1 to 300 characters each. Returns `reference_line`, `reference`, `trial` and `lang`. |

The SIP client resends only its current fictional plan and typed command. Defaults are ₹1,000,
₹6,000, no final drop and no quiz. A fresh English, Hindi or Malayalam mic session starts at those defaults.
The server emits the intent, current plan, computed model and finish flag, then a fixed reply.
A voice repeat uses the previous generated reply. The page can redisplay a typed answer locally.
Only an unambiguous whole amount in an accepted command changes a number. A quiz is practice
state under the client's control. It confers no authority.

For each of two 12-month paths, the least common multiple of the unit prices is a shared
denominator. Integer addition accumulates the units. The closing price is ₹100 or ₹80 after
purchase twelve. Each displayed value is rounded independently from the unrounded position.
The four and five payment balances subtract one SIP and the selected count times sample A's
weekly instalment from the fictional budget. [Worked calculations](SIP.md)

`web/story-field.js` and `web/stage-field.js` reuse the procedural fingerprint renderer.
The story has a motion toggle, four native scroll sections, and explicit audio start. Both views
provide a static fallback. The stage reads the existing audio analyser and structured grades.
The five concentric bands run from cash at the centre to total at the edge.
The stage sizes its copy of the WebGL shader in local pixels. Five numbered lines
end at points computed from the same ring geometry as the original conversation.
A short arc keeps the first answer. A staggered pulse follows each changed check.
One animation loop handles speech and feedback without delaying the transcript or audio.
Reduced motion uses a static SVG tracking each current check and cancels pending pulses.
Colour is accompanied by text. Private questions and choices use neutral artwork. The guide
and labs use smaller prints. No extra microphone stream or recording is needed.

`web/story.js` reads the first sample by ID. The first two scenes fetch fixed guide answers
and draw the seek bar from each local MP3. If decoding fails the native slider stays available.
Rain and dust follow the clip clock. Pausing freezes them and reduced motion hides them. An abort controller isolates every new scene and language selection. No mic or recording starts.
The web server allows only listed artwork and fonts alongside the existing page and audio types.

For the last scene the server runs the same synthetic opening as the reply lab, checks the five
grades and private opening, then feeds fixed words into the normal session. English and Hindi
use a demand followed by agreement. Malayalam closes immediately on a demand, so the example
uses both clauses in one turn. Only these fixed scripts can yield a story receipt. No client
choice can specify a grade or verdict. The free reply endpoint remains separate. A story
receipt travels via `samjho_story_receipt` to `/proof#story`. The Stage receipt has its own key.

`/guide` uses fixed topics, asks the lender to clarify unspecified terms and avoids personal
advice. `web/guide.js` computes each weekly surplus or shortfall locally. A calendar uses UTC dates at seven-day intervals, groups payments by month and marks the first date above a fixed monthly budget. The two samples start at fictional dates. The slider and date never leave the browser. Selecting a sample
passes its ID and language to `/stage`. Voice guide mode keeps the last topic for repetition
within its socket, supports stop and rejects recording. For six standard topics a matching synthetic
MP3 can play at normal or 0.8 speed without a microphone or service keys. `clip_name` combines
language and the first 20 hex characters of SHA-256 of the UTF-8 answer text. A missing or changed
clip name leaves the written answer available. No guide path creates a decision, receipt or queue row. A typed question still reaches the server and spoken input still goes to Sarvam.

In `app/payment_month.py`, sample A has a ₹4,500 practice budget and four then five due dates.
B has ₹3,000 and reverses the order. The guide computes the balance with integer arithmetic.
The mic keeps its turn in the socket. Typed practice passes an optional `month_stage` of
`first` or `second` to `POST /api/guide`. The answer includes a `month` object for the display.
A standalone prediction reveals the calculation. An unclear reply gets no credit. A question
on another recognised topic or a stop leaves the exercise. The 18 prepared clips cover three
turns, both examples and all three languages. The other 30 guide clips cover six topics for both loans across three languages, sharing identical
answers within a language. With the app running locally they play offline. The server returns
an `audio` URL for a clip served by `GET /static/spoken/{filename}` or null. `python scripts/build_guide_audio.py` checks
for missing clips without contacting a provider. Its explicit `--generate` option uses Sarvam
credits and local ffmpeg to render missing files. `tests/test_spoken.py` checks the expected
set, text-to-file mapping, serving and text fallback. It cannot check pronunciation.

Another 20 generated clips come from `app/wording.py`. The lender page can carry the
selected fact name into a sample A rehearsal. `web/pilot.js` picks A or B using one random
bit. A facilitator can mark an outcome only after playback finishes. Discard and playback
failure do not score. The tab holds aggregate counts by fact, language and version. No
identifiers or audio are collected. Cost estimates use aggregate inputs, including staff
minutes at the hourly rate. See the [pilot method](PILOT.md).

`/lab` runs two fresh synthetic sessions on the first loan. Both play the opening through the
privacy step and require all five first checks correct before offering a reference agreement
and a trial ending. A second line only runs if the first left the session active. Return decision,
scores, event identifiers, case codes, pending status and follow-up availability. The trial
does not return typed words, session ID, record, question details or receipt. A trial may still
be waiting after two replies. Nothing in the lab changes the live stage or seeded queue.

The optional mic uses `VoiceChallenge` with a fixed sample. It retains at most one reply for
the follow-up and clears it when finished or disconnected. It emits a `challenge` event with
a structured result and a finished flag, followed by a spoken lesson. A stop or invalid turn
returns no result. No raw transcript, signed proof or case is published outside the exercise.

## 6. HTTP, browser scope and live events

**How the opening moves.** [The story](../web/story.js) uses the centre of the viewport to
choose the active chapter. [The print](../web/story-field.js) uses a separate value between
zero and one, the fraction of the distance travelled to the first chapter. Each animation
frame eases toward that value and interpolates the centre, size, lighting and background.
Keeping the ridge count fixed avoids a visible jump as the print gets smaller. Paused and
reduced-motion views use the chapter endpoints. The SVG fallback moves a single drawing.

**How the speakers differ.** [Stage](../web/stage.js) labels each turn. [The two layouts](../web/focus.css)
place the borrower on the right in rose and Samjho on the left in cyan. Microphone activity
can tint the outer ridges. The five inner bands follow the graded facts independently.
The tab icon uses a local SVG and a three-size ICO fallback.


`GET /healthz` reports process health. Its JSON remains `{"ok": true}`. A 40-digit hexadecimal
`RAILWAY_GIT_COMMIT_SHA` adds the first 12 characters as `X-Samjho-Revision`. Otherwise the
header is omitted. This identifies a build and cannot establish service availability by itself.

`GET /api/status` installs a viewer cookie and returns
readiness for text, speech, optional question support (`extract`), phone, recording, replay,
a masked demo destination and whether access control is configured. It does not probe all external
services. `APIPrivacy` adds same-origin resource and no-store headers for API responses and
rejects cross-origin browser POSTs when an Origin is supplied. Browser and watch sockets check
the origin too. If Host exactly matches `RAILWAY_PUBLIC_DOMAIN` ignoring case, the expected
browser origin is HTTPS even when the final hop is HTTP or WS. This also sets Secure on new
viewer cookies. Other hosts use the transport scheme visible to the worker. Non-browser
clients may omit Origin. Body limits for text, guide, both labs and call paths
are 16 KiB. The statement and full-record routes enforce streaming limits separately.

`samjho_viewer` contains a random token and HMAC-SHA256 signature. It is HttpOnly, SameSite Strict
and Secure over HTTPS. The secret is regenerated on restart. The queue and watch hub use only the
viewer ID. This scopes a browser session. Shared tabs or a shared browser can share that scope.

| Endpoint | Contract |
|---|---|
| `POST /api/text/start` | Optional `lang` and `loan`. Set or reuse a viewer and return `session_id`, `events` and public `loan`. |
| `POST /api/text/say` | `session_id` and `text` of at most 500 characters. Reject a longer reply whole. Return `events` and `done`. |
| `POST /api/text/end` | `session_id`. Call `abandon` and return `events` and `done`. |
| `WebSocket /ws/browser` | `lang` and an optional sample `loan`. Select at most one of `guide=1`, `lab=1` or `invest=1`. Neither lab takes a loan selector. Practice rejects recording. SIP voice supports English, Hindi and Malayalam beta. Ordinary sessions accept `record=1` only with recording enabled. |
| `POST /api/call` | `phone`, `consent: true`, optional `lang`, `loan`, `k` and `record`. Return `ok`, `watch_id`, shortened `call_id` and masked `to`. |
| `/ws/watch?id=…` | Follow the matching call with the initiating viewer cookie. The ID alone grants no watch or hang-up permission. |
| `POST /api/call/end` | `watch_id` plus the initiating viewer cookie. Request hang-up, returning `ok` or 404 for an unavailable call. |
| `WebSocket /ws/twilio` | Phone provider stream authenticated using the pending one-time token and matching call SID. |

Typed records use a registry lock for lookup and a per-session lock for sequential turns.
Recheck expiry under the lock. Wrong viewer, missing ID or idle expiry returns 404. The registry
allows 200 sessions, a 30-minute idle lifetime and 30 starts per address per minute. A browser
speech socket requires a valid viewer except for direct loopback. The stage phone request explicitly
disables replay recording.

Typing returns arrays of events. Browser audio interleaves binary packets with JSON events.
Phone events go to the watch hub separately. `say` carries spoken text and an English rendering.
`heard`, `state`, `fact` and `case` update the UI. A `record` event contains the full record
and an optional `receipt`. Other events include `latency`, `call`, `clear` and the guide topic.
Operational cases such as `VOICE_UNAVAILABLE` are transport notices. They are distinct from
sealed review cases.

## 7. Speech worker and failure handling

`app/voice.py` builds Pipecat transport input, `EchoGate`, Sarvam STT, turn aggregation, `Brain`,
Sarvam TTS and transport output. `Brain` calls `session.hear` in a worker thread and combines a
reply's spoken lines. A shielded turn can finish before a later turn uses the same session.
An optional audio buffer collects mixed mono for consented recording.

Interrupted turns finish in order. For a pending privacy or decision prompt, the worker drops
stale speech. The session can recheck privacy after a short answer or repeat a choice question
that was never sent. Reports and refusals remain actionable. An interrupted completed decision
can be published once without a recap. A broken connection can still prevent delivery.
The browser arms its 25-second audio wait when it creates the socket and on each `say`.
The first non-empty audio packet cancels the wait. The timer excludes permission prompts
and thinking time. A failed setup, lost device or expired wait releases the mic. The phone can rearm its reminder
after a voice detection without a transcript.

| Parameter | Browser including guide | Phone |
|---|---|---|
| Audio | PCM16 mono at 16 kHz via `BrowserSerializer` | Twilio Media Streams at 8 kHz via `TwilioFrameSerializer` |
| Sessions | Four concurrent, 480 seconds | Two concurrent, 480 seconds on the call, 510 seconds on the pipeline |
| Interruptions | Half duplex. Browser sends silence while waiting for audio, during playback and for a 0.3 second tail. The independent server gate has a 0.25 second tail. | Voice onset while quiet. A two-word threshold during ordinary speech. Detected amount read-outs mute input. |
| Idle | No phone idle timer | Up to two nudges after 12 seconds of silence following speech |

A missing chunk is different from silence. Even a quiet microphone sends frames.
The browser checks for frames every 1.5 seconds. If a visible, listening tab misses an
interval, it reconnects the audio graph once per outage. **Resume mic** on Stage and SIP
can request fresh input on the same socket. It cannot revive a closed connection.
Both paths respect playback and the echo guard.

Hindi speech hints omit schedule words. On browser and phone, a first weekly answer
waits for another turn about the next payment after Monday. Other facts remain intact.
The extra prompt does not use a repair round. Explicit, conflicting weekly and monthly
answers need clarification. A separate monthly meeting can coexist with weekly payments.

`web/mic-worklet.js` sends 20 ms chunks. The speech service uses `saaras:v4` in mixed-language
mode with language-specific hints and `bulbul:v4-flash`. The Hindi and Malayalam profiles select
`kavya_hi_conversational` with their own language settings. English selects `ishita_en_customer`.
Silero VAD uses confidence 0.7 with 0.2 second start and stop. Turn-end waits are 0.6 seconds in
`consent`, `alone`, `private` and `final_consent` and 0.9 seconds otherwise. The amount guard
uses recognised digits or currency words. It can miss a spoken amount. Latency is measured from
speech end to first reply audio. Drop observations before the first completed user turn or longer
than time since that turn plus three seconds.

For phone prompts `Brain` tracks pending playback and when the caller started speaking.
A bare no before a final question begins can refer to the preceding question. A direct
refusal still closes. The 25 second deadline waits for output to start, never for a person
to answer. The carrier socket wrapper bounds each write at three seconds. It surfaces a
failed write before the transport library can swallow the error. A setup failure can still
seal an incomplete record. The hangup handle is retired on success or teardown. Only one
hangup request can be in progress per call and a transient failure allows a retry.

`web/rehearsal.js` is opt-in on Stage. A mic or phone start increments an unknown count
before the outcome is known. An observer can revise that attempt before starting another.
Only aggregate counters, the greatest reported service latency by channel and language,
and the enabled setting are kept in session storage. The tally does not include words,
phone numbers, identity, per-attempt times, grades or loan decisions. A received record
can describe a dropped call. It is not counted as a successful rehearsal by default.

`VoiceFailureGuard` in `app/voice_failure.py` watches processors and the worker. It marks handled
frames, replaces sensitive details with a generic reason and clears the exception. A transient
failure marks the next transcript for discard. The worker nudges instead of grading that transcript.
Three errors within five seconds, a closed socket, setup or pipeline timeout, lost usability,
fatal, permanent or quota errors can stop the worker immediately.

On shutdown, block new turns, attempt abandonment of an unfinished session, send a generic
`VOICE_UNAVAILABLE` notice when possible, then cancel the worker. A timeout can trigger a direct
socket close. The Twilio serializer can request hang-up on cancellation. Finalisation runs before
saving any requested recording. A blocked socket, already running turn or process failure can
prevent the notice or record reaching the browser. Start a fresh check or type instead. Guide
abandonment only closes practice.

## 8. Phone access and limits

`CallDesk.place` checks `CALLS_ENABLED`, provider credentials, public callback base, the judge
code when set, permission, a valid Indian mobile and call capacity. The optional `demo` alias
requires a configured code and destination. The pending request retains the viewer, selected loan,
language, reservation, masked number and recording choice. Twilio receives a 30-second ring
timeout and the stream token as a custom parameter. Claim once within 120 seconds for the expected
call SID. Release the reservation on expiry or completion. The watch hub retains the first 500
events for late viewers. A subscriber falling 500 events behind is disconnected. The hub
checks the one-hour lifetime on access or when a new channel opens. This is lazy expiry,
so an idle process may retain data longer.

`CallLimiter` uses rolling windows and a salted HMAC of the number. Configuration loads on first
use. Invalid limits fall back to their individual defaults. A restart clears these counters.

| Limit | Env name | Default | Inclusive range |
|---|---|---:|---|
| Seconds between calls to a number | `LIMIT_NUMBER_COOLDOWN_SECS` | 1800 | 60 to 86400 |
| Calls per number in 24 h | `LIMIT_NUMBER_PER_DAY` | 3 | 1 to 20 |
| Calls per IP in 1 h | `LIMIT_IP_PER_HOUR` | 3 | 1 to 100 |
| Calls overall in 24 h | `LIMIT_GLOBAL_PER_DAY` | 40 | 1 to 200 |

A ringing reservation holds a concurrency slot for 90 seconds. Owner numbers bypass per-number
and per-IP limits while retaining the global limit. `client_ip` only considers forwarding headers
from loopback. These controls assume a trusted deployment path and one process.

Focus view reuses the Stage DOM, input handlers and five grade states. The seals show the current
facts, including checks that reopened. The optional browser mic meter reads the active audio
analysers, requests no extra permission and stops when hidden. The illustrative opening waveform
is static. Long captions can pause a running example for reading.

## 9. Ledger, verification and receipts

The **ledger** is the session's ordered event log. A **seal** is the final SHA-256 digest,
a value calculated from every entry in order. A **receipt** signs selected fields and
that seal so a verifier with the trusted public key can check the issuer's summary.

```mermaid
flowchart TD
    A["Session events"] --> B["Link each ledger entry to the last hash"]
    B --> C["Append summary and session end"]
    C --> D["Full record and final seal"]
    D --> E["Try to sign selected fields"]
    E --> F["Record event with optional receipt"]
    D -->|Live test| G["Copy for review"]
    G --> H["Queue in process memory"]
    G -.->|If enabled and verified| I["Encrypted local instruction"]
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef choice fill:#ffda94,color:#202317,stroke:#bf792c
    class D,F core
    class I choice
```

The branches show how the worker uses the finished record. [`_finish`](../app/flow.py) prepares the
`record` event before attempting the live review copy. It returns events to the transport
after that attempt. A browser disconnect can therefore hide a result already in Review.
The optional recovery write runs inside [`records.add`](../app/records.py) before insertion
into the in-memory queue. The recovery file holds only the full seal, decision, step and
channel. The [replay recorder](#11-recording-playback-and-privacy) is separate.

| Session activity | Event sent to the browser | Entry in the ledger |
|---|---|---|
| Caller replies | `heard` | `heard`, including the active state and target in Hindi and English |
| Session speaks | `say` | `said`, the line selected by the session. Playback can still fail. |
| Cash changes after correction | `fact` with expected amount and round | Another `verdict`. The earlier entry stays intact. |
| Report raises a hold | `case` with `HOLD_REVIEW` | `case`. A transport warning such as `VOICE_UNAVAILABLE` does not add a review case. |
| Session closes | `state` set to `done`, then `record` | `summary` and `session_end`. The receipt sits outside the ledger. |

[`Ledger.append`](../app/record.py) adds `seq`, millisecond-resolution `t`, `kind` and event data. The ledger can
include `session_start`, `said`, `heard`, `answered`, `question_for_lender`, `verdict`, `case`,
decision checks, `terms_read_back`, `consent`, `abandoned`, `summary` and `session_end`.
A timestamp rounding to a whole second would lose its decimal in browser JSON, so every
such value gets a 1 ms offset. Whole rupee values use integers.

```text
canon(entry) = json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
head = "0" * 64
for entry in entries:
    head = sha256_hex(utf8(head + canon(entry)))
seal = head
```

`Session.summary` stores `session_id`, `loan_id`, `language`, five `facts` with status,
parsed value, quoted evidence and repair count, `first_answer`, `understood_all`,
`right_first_answer`, `right_after_samjho`, `extra_money_reported`, `questions_for_lender`
and `consent`. An absent private answer may stay null. A recorded demand can remain true despite
a later change of subject. The final record adds `entries` and `seal_sha256`.

`verify_record` recomputes the chain and compares the complete top-level summary against the
sealed copy. `POST /api/verify` accepts up to 500,000 bytes of a disposable full record and returns
`valid`. This sends the copy to the server. It cannot issue a receipt. A consistent rewritten
chain could pass if an attacker also replaced the seal.

| Change made to a copy | Check that detects it |
|---|---|
| Raise the displayed first score from 4 to 5 | The displayed fields differ from the last `summary` entry. |
| Edit the recorded answer and leave the seal alone | Recomputing the chain yields a different seal. |
| Rewrite entries, summary and seal consistently | The chain alone can pass. Match the full record against the original signed receipt under a trusted key. |
| Change `review_needed` on a version 2 receipt | The Ed25519 signature fails even if the score and figures still match. |

`Session._finish` attempts [`receipts.issue`](../app/receipts.py) on its verified record with matching loan fields.
A signing error leaves the record available. A queue insertion error can likewise leave a valid
record outside the queue. The receipt consists of `document` and a base64 Ed25519 `signature`.
The domain prefix is `Samjho receipt v2` followed by a newline (v1 for legacy files).
The rest is compact, sorted ASCII JSON with `schema`, `mode` (an issuer label), `seal`,
`language`, `decision`, `before`, `after`, `sanctioned`, `fee`, `insurance`, `cash`, `weeks`,
`weekly` and `total`. Schema 2 adds a required Boolean `review_needed`. The queue and the
issuer both use `records.needs_review`. It describes the case at completion. No subsequent
review action changes this historical value. Schema 1 has no review status. Both versions
exclude speech, contact details, flags, questions and stated APR. The verifier checks the
exact fields, types, arithmetic and signature. With a record it also rebuilds the expected
summary from the same sealed session. Only the issuer attests to the mode label.

- `SAMJHO_SIGNING_KEY` takes a base64-encoded raw 32-byte private key. Absent configuration
  generates a temporary process key. Invalid configuration disables signing. `GET /api/receipt-key`
  exposes only the public key and mode.
- The [latest receipt view](http://localhost:7860/proof#latest) can read `samjho_receipt` from tab storage. `/proof` also accepts a local
  receipt up to 16 KiB. It checks the fields, rejects a supplied key in the file and verifies
  using the server's public key and Web Crypto. The receipt stays in the browser. The edit demonstration draws four rings of 64 strokes per SHA-256 digest, computed locally over the exact original and edited Ed25519 messages. Longer strokes encode ones. The browser counts differing bits. Verification uses the signature independently of this illustration. An edit exercise
  changes a disposable copy. A mismatch or unavailable check leaves the summary hidden.
- After successful verification, the staff exercise compares a reported whole-rupee weekly amount
  with the signed amount. Its projection uses the signed number of weeks. The difference is the
  projected total less the signed total. No recall tolerance applies. The input accepts one to eight
  digits without leading zeros, optional Indian digit grouping and an optional rupee sign. It
  rejects products outside JavaScript's safe integer range. No amount is saved, signed or sent. A new check,
  leaving the page or editing a copy clears the input. This is a comparison, with no access role or
  permission to collect, contact or approve. Legacy receipts still lack review status.
- Archive a trusted public key independently before a key change. The offline checker can verify
  the signature and optionally require a valid full record with the same seal. Neither check can
  establish what a caller actually understood, whether the transcript was accurate or whether
  outstanding reviews have closed.

```sh
python scripts/verify_record.py record.json
python scripts/verify_receipt.py receipt.json --key public-key.txt
python scripts/verify_receipt.py receipt.json --key public-key.txt --record record.json
```

## 10. Review and improvements

`records._handoff` selects one suggested step from the first matching row below. The choice
remains visible independently. No flag authorises contact or approval.

| Condition, in priority order | Step | Meaning |
|---|---|---|
| `HOLD_REVIEW` with any choice | `protect` | Preserve the choice and keep the report with an independent grievance officer. |
| NO | `close` | Respect refusal and close the request. |
| LATER | `wait` | Leave the decision open. |
| STOPPED, NOT STARTED or INCOMPLETE | `stop` | End the check without proceeding. |
| Clear | `file` | File the result only. |
| Any other result | `clarify` | Keep questions, affordability or other issues for independent review. |

`records.rehearse` verifies the stored chain and the supplied 16-character seal prefix on each
request. It never writes a case or changes the receipt. When [operator recovery](RECOVERY.md)
was enabled at close, the stored decision, step and channel under the full seal must also match.
Missing, altered or unavailable recovery blocks the exercise. A storage warning takes priority
over a Clear badge. Status at close remains historical.

`records.add` deep-copies a finished record into a locked deque capped at 500 entries. Channel,
viewer, masked contact, scenario and display timestamp sit outside the seal. Startup seeds nine
synthetic rows independently. Further tests can evict old entries. The browser polls approximately
every 1.5 seconds while refreshing successfully.

`_review_scope` applies to the queue, verification, handoff and insights endpoints. Without a configured `JUDGE_TOKEN` the caller sees
the synthetic examples plus rows matching its signed viewer. Missing or invalid cookies reveal
only examples. With a code, require `X-Samjho-Key` on each request and allow review across viewers.
Phone and custom statement checks use `k` in their POST bodies. Never put access codes in URLs.
The shared browser code can use tab storage. A code does not provide individual staff permissions.

| Endpoint | Data returned |
|---|---|
| `GET /api/records` | Newest visible summaries, optional `case` filter and `limit` from 1 to 500, default 100. Totals use visible rows before filtering. |
| `POST /api/records/{session_id}/handoff` | Supply `seal` (first 16 lowercase hex characters) and `step`. Missing or invisible cases return 404. Failed verification returns 409. A verified response can still have `allowed: false`, including for `redial` and `approve`. |
| `POST /api/records/{session_id}/verify` | Recheck the stored chain and sealed summary. Return `valid` and a seal prefix. Missing or invisible sessions return 404. |
| `GET /api/insights` | Aggregate the full visible queue before presentation filters. Return separate `live` and `synthetic` groups without transcript, session ID or contact. |

Rows expose first and latest fact states, repair counts, decision, flags, number of pending
questions, suggested action, a masked contact when available and a short seal. Typed proposals
show a short statement hash. Printing omits contact and speech. `Clear` requires YES, all five
green, no flag and no pending questions. Other rows need a person. Holds take priority over other
suggestions. Inspect every flag and respect the decision even if a different action is highlighted.
This queue cannot dispatch a case, recover a missing record or restrict a single report to a
designated grievance officer.

`app/insights.py` emits a session count, a focus fact or null and the following counts per fact.

| Field | Definition |
|---|---|
| `never_asked` | No recorded first check. The session might have ended during the prompt. |
| `asked` | Group sessions minus `never_asked`. A recorded grey verdict counts here. |
| `first_right` | First verdict green. |
| `missed` | `asked - first_right`. |
| `repaired` | First miss, final green and at least one re-explanation of that fact. |
| `prompted` | First miss, final green without its own re-explanation, possibly during another fact's correction. |
| `unresolved` | First miss and final state other than green. |

`missed = repaired + prompted + unresolved`. Choose the most first misses, then more unresolved,
then teaching order. If no misses exist, focus is null. The recommendation ignores acceptance.
Small samples, unasked facts, mixed loans, missing sessions and queue eviction limit interpretation.
A correction following a prompt does not establish that the prompt caused it.

## 11. Recording, playback and privacy

- Saving a replay requires `RECORDING_ENABLED` and a recording request with permission. Guide mode
  forbids it. `Recorder` can write timed `events.jsonl`, mixed mono `audio.wav` and a final
  `manifest.json` with session and permission information. A session without a heard event is
  skipped. A consented recording may remain on disk after a server restart.
- Playback has independent rules. `SAMJHO_REPLAY_DIR` must resolve to a separate prepared demo
  directory outside the default `replays/` tree and its ancestors. Both peer and host must be
  loopback with no proxy forwarding headers. Paths, session IDs, aliases and manifests are
  checked. `GET /api/replays` otherwise returns an empty list. Missing or disallowed
  `/api/replays/{rid}/events` and `/api/replays/{rid}/audio` return 404.
- `web/replay.js` plays saved events against the audio clock. Number masking can change a saved
  event. Treat the file as sensitive replay material. Audio remains unredacted. Keep recordings
  private and use only intentionally prepared synthetic material for demonstration.
- The stage hides private responses and masks recognised mobile numbers. Raw Hindi and English
  ledger entries and operator events can contain spoken text. A watch channel may include the
  complete record. Even a signed receipt reveals figures and a choice.
- `app/voice_logging.py` suppresses provider diagnostics and filters selected access and error
  logs. Call identifiers are shortened and phone numbers masked. Proxies, provider logs, browser
  storage, exported files and the classic page's external scripts require independent review.

## 12. Verification and limits of evidence

Run `python -m pytest -q` in the project environment for the **3,929 tests** and
`python -m eval.run_eval` for the separate text evaluation. The latter reads labelled JSONL,
grades against the first sample and compares the expected facts. The current set contains
53 synthetic phrases, 71 expected checks, 71 correct, zero false passes and zero false failures.
A false pass returns a failing exit status. The evaluation excludes speech recognition, unlisted
facts, Malayalam conversation quality, safety of novel replies and real borrower outcomes.

The Python suite exercises grading, sessions, language routes, guide and challenge behaviour,
record integrity, receipt signing, scope isolation, review counts, voice handling and phone limits.
The [test guide](TESTING.md) includes a separate Node suite for browser voice, attempt counts,
the payment calendar and exact receipt comparison. These checks cannot establish carrier delivery.
Use [BUILD_LOG.md](BUILD_LOG.md) for dated manual results and [ROADMAP.md](ROADMAP.md) for
independent language, service and pilot checks still needed.
