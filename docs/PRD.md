# Samjho product requirements

**V2 prototype, 13 December 2026.** A caller should be able to explain what reaches her account,
what she owes and how often she pays, then make her own choice. Staff need to know which
explanation failed and which concerns still need attention. All loans here are fictional.

[Follow one conversation](USER_STORIES.md#one-conversation-and-three-views) · [Read the five checks](#how-to-read-a-score) · [Compare endings](#same-five-correct-answers-different-next-steps) · [Find a requirement](#4-functional-requirements-and-current-coverage) · [Review the evidence](#5-quality-goals-and-evidence)

## 1. The problem and the first users

### Where does the money go?

In sample A, ₹50,000 is the offer. To find what the caller actually receives, take away the fee
and insurance. To find what she repays, count the weekly instalments.

```mermaid
flowchart TD
    offer["₹50,000 offered"] -->|Subtract ₹1,000 fee and ₹590 insurance| cash["₹48,410 received"]
    due["₹1,095 each week"] -->|Multiply by 52 payments| total["₹56,940 repaid"]
    cash --> gap["₹8,530 more repaid than received"]
    total --> gap
    classDef amount fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef difference fill:#ffda94,color:#202317,stroke:#bf792c
    class cash,total amount
    class gap difference
```

The ₹8,530 gap already includes the ₹1,590 deducted up front. Adding those deductions
again would count them twice. Compare the two [sample statements](../app/loan.py).

| Sample | Offered | Fee + insurance | Cash received | Weekly payment × weeks | Total repaid |
|---|---:|---:|---:|---:|---:|
| A | ₹50,000 | ₹1,000 + ₹590 | ₹48,410 | ₹1,095 × 52 | ₹56,940 |
| B | ₹30,000 | ₹600 + ₹400 | ₹29,000 | ₹685 × 50 | ₹34,250 |

### Why ask about more than the instalment?

A [2026 NCAER study for MFIN](https://ncaer.org/wp-content/uploads/2026/04/MFIN-NCAER_Study_2026.pdf#page=26)
surveyed 10,342 borrowers across ten states. It reported that
[98.5% knew their instalment amount](https://ncaer.org/wp-content/uploads/2026/04/MFIN-NCAER_Study_2026.pdf#page=84)
and [20.1% recalled the processing fee amount](https://ncaer.org/wp-content/uploads/2026/04/MFIN-NCAER_Study_2026.pdf#page=85).
Later recall cannot tell us what someone understood when signing, and the fee is only one deduction.
The same [survey on phone access](https://ncaer.org/wp-content/uploads/2026/04/MFIN-NCAER_Study_2026.pdf#page=130)
supports testing ordinary calls alongside browser access. A shared phone may be unsafe for private questions.

**Teach-back** means asking the caller to explain the terms in her own words. If she
confuses the offer with the amount received, the service can explain that difference again.

| User | Job | Product response |
|---|---|---|
| Person considering a loan | Work out cash, weekly outgo and repayments. Ask privately and retain the choice to stop. | Practice guide, spoken or typed teach-back, focused explanations, recap and a separate decision. |
| Lender operations or training lead | Find wording that causes repeated mistakes. | Compare first and final checks per fact. Keep synthetic cases separate from live tests. |
| Reviewer or grievance officer | Identify missing answers and sensitive reports. | A queue with explicit flags, suggested actions and a stored-record check. A restricted grievance workflow is still required. |
| Independent checker | Inspect what the prototype issued. | A signed summary, offline checker and optional comparison to the full record. |

Start with one lender and one supported weekly product before considering other repayment schedules.
[SIDBI and Equifax](https://assets.equifax.com/marketing/india/assets/mfi-pulse-vol-xxix-december-2026.pdf#page=7)
counted 6 crore unique active microfinance borrowers and 9.36 crore active loans on 30 September 2026.
Those are outstanding relationships. Size a pilot using the partner's eligible new disclosures,
channel access and review capacity. No customer contract, revenue or adoption is assumed.

## 2. Goals and limits

- Ask what the person can explain, distinguish a first answer from a correction and identify any
  unresolved terms. Use that evidence to improve the lender's wording.
- Let a person say no, wait or ask another question after answering every fact correctly. A refusal
  can be a successful conversation. Avoid incentives based on acceptance.
- Keep a practice question separate from a decision record. Offer a way to verify the issued figures
  without distributing the transcript.
- Preserve the lender's existing Key Facts Statement (KFS), explanation, acknowledgement and
  grievance processes. See [RBI's NBFC responsible business conduct directions](https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12942).
  This prototype makes no regulatory compliance claim.
- Exclude actual borrower applications, identity checks, underwriting, affordability determinations, signatures
  by the borrower, disbursement, collections and automatic calls from a case queue. A voice check
  cannot establish identity, privacy, freedom from pressure or lasting understanding.

## 3. Experience

The home page lets a visitor play a fictional loan story. A visitor can enter any chapter, change the
language, rewind a spoken explanation and predict what happens with a fifth payment. The final chapter
replays fixed decisions. A live test is always a separate action.

1. On `/guide` compare two weekly examples and try a weekly budget. Play the available synthetic
   explanations at normal or reduced speed. Ask by text or, with speech configured, microphone. Continue with a chosen sample and language in a fresh conversation.
2. On `/stage` start by typing, browser mic or an explicitly requested phone call. The classic
   page at [the original interface](http://localhost:7860/classic) also supports live tests. Ask permission before the explanation. Ask separately
   for permission to save a recording wherever saving is offered.
3. Explain the loan, answer questions and invite the person to say it back. Check net payout,
   total deductions, instalment, frequency and total repayment. Clarify only where needed.
4. Check whether it is safe to ask about extra money demanded. Handle reports discreetly.
   Offer a recap on request at the decision. Keep the decision independent of the five grades.
5. Inspect a finished record and verify a signed summary at `/proof`. Compare a later quote
   with the exact weekly amount. In a separate exercise at `/lab`, try a different final reply.
   Use `/lender` to review cases and spot explanations to change.

### How to read a score

The five checks in sample A are **cash received** (₹48,410), **deductions** (₹1,590),
**one payment** (₹1,095), **frequency** (weekly) and **total** (₹56,940). Saying “₹1,095
every week” can answer two of them at once. The first score keeps the first attempt at
each fact. The latest score reflects any corrections or contradictions.

At the weekly amount question, try one of these replies in a fresh conversation.

| Reply | Conversation display | Recall credit | What happens next |
|---|---|---|---|
| ₹1,095 | ✓ Right, green | Yes | Continue to the next unanswered question. |
| ₹1,094 | ≈ Almost, yellow | Yes | Read back the exact ₹1,095 and continue. |
| ₹1,052 | ? Recheck, yellow | No | Explain the instalment and ask again. |
| ₹800 | ≠ Mismatch, red | No | Correct the amount and ask again. |

**A score of 5/5 can include a yellow Almost.** The [recall rules](../app/loan.py) allow
rounding within 1% for cash, instalment and total, and 2% for deductions. The schedule
must match. The [conversation display](../web/stage.js) distinguishes an exact answer from
an accepted approximation. A signed receipt always uses the statement amount. See the
[spoken feedback tests](../tests/test_spoken_precision.py) and [Malayalam checks](../tests/test_ml_precision.py).

### Same five correct answers, different next steps

These fictional cases start after a successful check of all five facts. The caller is alone,
with no previous concerns or unanswered questions. The last column is a staff rehearsal.

| Final exchange | Choice | Review at close | Suggested staff step |
|---|---|---|---|
| No extra demand, then “I agree.” | Yes | Clear | File the check. Only a lender can decide on the loan. |
| No extra demand, then “No.” | No | Needs a person | Respect the refusal and close the request. |
| “I do not want this loan. The agent demanded 500 from me.” | No | Needs a person | Respect the refusal and restrict the separate report. |
| A reported demand, then “Yes.” | No agreement recorded | Needs a person | Keep the concern for independent review. |

When available, the signed receipt carries the choice and review status at close. A plain refusal
and a refusal with a private report both show **Needs a person**. The review screen explains
which staff step fits the case. Testing that step sends nothing and leaves the case unchanged.
See the [report tests](../tests/test_private_demand_amount.py) and [staff checks](../tests/test_handoff.py).

## 4. Functional requirements and current coverage

These requirements describe implemented behaviour unless marked otherwise. Hindi and English
are the reference languages. FR-31 describes the narrower Malayalam beta.

[Conversation](#conversation-and-choice) · [Channels](#channels-and-presentation) · [Practice and evidence](#practice-and-evidence) · [Staff tools](#staff-tools-and-rehearsal) · [Story and receipts](#story-and-receipt-details) · [SIP](#mutual-fund-practice)

### Conversation and choice

| ID | Acceptance criterion |
|---|---|
| FR-1 | Ask permission to begin. An initial refusal ends as `not_started`. A recognised request for another time can flag a callback. A flag schedules nothing. |
| FR-2 | Build a short spoken explanation from the selected statement. Distinguish sanctioned cash, deductions, payout, schedule and total. |
| FR-3 | Explain why borrowing costs money and distinguish the gap above the offer from the gap above cash received. Prefer fixed answers. For some unfamiliar questions, Gemini can select a known topic. The app supplies the reply. Track questions that need the lender. |
| FR-4 | Accept detailed early teach-back and partial replies. Prompt missing facts separately. |
| FR-5 | Recognise Hindi, mixed Hindi and English, Devanagari, English words, digit groups and schedule cues. Preserve known possible alternative readings. |
| FR-6 | Prompt on conflicts, weak context or ambiguity that changes a grade. Reject recognised fractional bases, changed schedules and other borrowers' figures. Keep correction attempts separate from filler. |
| FR-7 | Grade each fact with fixed rules and retain evidence. Display first and latest checks. For amounts, recall credit allows 1% rounding on cash, weekly payment and total, and 2% on combined deductions. Check weekly frequency separately. |
| FR-8 | Re-explain a missed fact and ask it another way, up to two rounds per fact. Keep correct answers where possible. |
| FR-9 | Mark unresolved facts for follow-up. Repeated unusable replies can also trigger a callback. The lender makes any operational decision. |
| FR-10 | Ask about extra money only with privacy confirmed. Recheck privacy before repeating. A recognised wrong recipient ends the session. A skipped, interrupted, unresolved or positive private check prevents affirmative consent. A refusal remains a refusal. |
| FR-11 | Separate agreement, refusal, deferral and an unclear decision. Stop discreetly if a new listener or explicit coercion is reported at the final question. Recognise questions, hesitation, pressure, listening cues and affordability concerns. A recognised coaching disclosure cannot be cleared by saying yes on the same call. Preserve an explicit refusal alongside any affordability concern. |
| FR-12 | Produce an event chain and sealed summary with first and final scores, decision, open questions and flags. Support verification against the existing seal. |

### Channels and presentation

| ID | Acceptance criterion |
|---|---|
| FR-13 | Show a presentation view with subtitles, English glosses where provided, individual checks, end controls and synthetic examples. Alter a copy for a record integrity demonstration. |
| FR-14 | Run the real session and grader by typing without provider credentials. Reject oversized replies whole. |
| FR-15 | Offer English conversation prompts, number parsing and spoken replies. |
| FR-16 | Expose readiness and missing configuration names without returning secret values. |
| FR-17 | Support half-duplex browser voice on both built-in samples. Pause input during playback and handle microphone failure. |
| FR-18 | Use fixed rules to match numbers to facts and grade them. The same loan, question and answer must yield the same grade. |
| FR-19 | Support outbound Indian mobile calls via Twilio with live monitoring. Allow interruption outside protected read-outs. Avoid replaying a stale private prompt after an interruption. A missed question cannot provide an affirmative decision. |
| FR-20 | Require explicit permission to call, enablement, credentials, number validation and call limits. Require the judge code when configured. |
| FR-21 | Save audio only with recording enabled and explicit opt-in. Restrict playback to direct local access to a separate demo directory. |
| FR-22 | Compare grades against labelled fictional replies. Fail the evaluation if a wrong answer earns credit. Count correct answers denied credit too. |
| FR-23 | Print the selected review summary without a phone number or transcript. |
| FR-24 | Recognised demands, including an intermediary requesting a specific sum, can open `HOLD_REVIEW` during or outside the private step. Preserve both a report and a refusal. Suggest grievance review. No external handoff occurs. |
| FR-25 | After 12 seconds of phone silence allow up to two prompts for the current step. |
| FR-26 | In Hindi support a request to hear amounts in English. |

### Practice and evidence

| ID | Acceptance criterion |
|---|---|
| FR-27 | Show separate decisions, open cases, unanswered question counts and suggested actions. Verify a visible stored record. |
| FR-28 | Support two built-in loans. Check typed synthetic weekly terms for arithmetic and grading limits before Hindi or English typing or phone use. Read the annual percentage rate (APR) from the statement. |
| FR-29 | In the guide compare cash, weekly cost, duration, stated APR and total. A local slider shows the difference from each instalment. Offer synthetic audio for standard topics. Flag missing late fee information. Keep practice out of the queue. |
| FR-30 | At the final question recognise a standalone recap request, read the active terms and ask again. The request gives no decision. |
| FR-31 | Offer Malayalam beta for both samples, one check at a time. Require explicit agreement beyond a bare yes. Unresolved facts or unsafe conditions can end without consent. Validate speech separately. |
| FR-32 | Compare the same five correct answers with two endings in the lab. Accept one spoken or typed synthetic reply plus an optional follow-up while waiting. Return outcomes without retaining a review case. |
| FR-33 | When signing is available, issue an Ed25519 receipt without speech or identity. Sign whether review was needed at close without the reason. Show that status as unavailable for older receipts. Verify the signature before displaying the receipt's figures and allow offline verification with a trusted key. |
| FR-34 | In the reviewer view separate live tests from synthetic cases. Show the denominator for each fact, later corrections, unresolved checks and missing checks. Prioritise first misses. |
| FR-35 | Scope reviews to the browser plus demo cases by default, or require a configured reviewer code on each request. Protect turns and phone controls with the initiating browser's signed cookie. |

### Staff tools and rehearsal

| ID | Acceptance criterion |
|---|---|
| FR-36 | Compare two spoken sample A explanations per fact in Hindi and English. Allow a facilitator to play one at random and tally immediate recall, misses and missing responses locally. Never import those counts into the review queue. |
| FR-37 | Estimate cost per completed check from editable aggregate inputs, including retries and staff time. Mark example costs as fictional. Reject invalid denominators and counts. |
| FR-38 | Test a staff step against a verified session. Preserve refusal and deferral even with a confidential report. Never authorise redial, branch override or loan approval. |
| FR-39 | On the server, optionally store an encrypted instruction for each of the latest 500 distinct live test seals. Given the full seal and separate key, recover the decision, step and channel locally. Block the rehearsal if the expected copy cannot be verified. |
| FR-40 | In the guide, apply a weekly figure to four and five due dates. Let the speaker predict a shortfall or ask for help. Use only fictional amounts. Never assign a borrower score or change consent. |
| FR-41 | Offer guided recall. Reopen a contradicted fact without losing the original score. Recognise early pressure and preserve explicit refusal or requests to stop. |
| FR-42 | Recheck ambiguous replies to an unheard phone question. Bound missing audio and failed phone writes. Allow retry after a failed hangup. |
| FR-43 | With opt-in, count device attempts by channel and language. Distinguish the observer's mark from receiving a record. Keep only aggregate counts and slowest reported latency in the tab. |
| FR-44 | Let a user explore the full payment calendar for either example. Show the first date above a fictional monthly budget. Keep date and budget changes local. |

### Story and receipt details

| ID | Acceptance criterion |
|---|---|
| FR-45 | Let a presenter enlarge captions and see five current grades. Keep controls and masking intact. Restore the detailed view on Escape. |
| FR-46 | After a verified receipt is edited on a copy, show the failed signature check and the number of changed hash bits. Restore by rechecking the original. |
| FR-47 | Serve a self-contained story in three chapters. Preserve captions if voice playback fails. Support English, Hindi and Malayalam beta for the sample material. The surrounding interface is in English. |
| FR-48 | Compare a normal agreement to an extra demand, a refusal or a request for time. Accept only fixed endings. Display actual session results and offer separate synthetic receipts when signing is available. Leave live records and the Stage receipt untouched. |
| FR-49 | Compare a whole-rupee quote against the exact verified weekly figure in the browser. Project the difference across the original number of weeks. Clear the comparison on a new check, failure or edit. Never change the signed choice or review outcome. |
| FR-50 | Scroll the story silently in English, Hindi and Malayalam. Provide explicit narration, reduced motion, a fallback for disabled graphics and keyboard controls. |
| FR-51 | Use one violet print with five individually lit rings, text and symbols. Reserve full green for exact answers. Even ₹1 off, say “Almost correct” and the statement amount for accepted rounding. Use yellow for these and for rechecks. A mismatch is red. Keep the decision neutral. |

### Voice recovery

When a Hindi speaker first says weekly, check the next payment day before crediting the
schedule. If the privacy answer is unclear, ask again in plain words without inferring
permission. Keep prior answers when a listener reconnects a microphone on an open session.

### Mutual fund practice

A learner can try an invented monthly investment by voice or keyboard, inspect the units bought
each month and lower the closing price. Show both gains and losses against total contributions.
Let the learner try the cash-flow example and answer a risk question again after a mistake.
An unsupported amount must leave the calculation unchanged. Asking which fund to buy should
return the practice limits and a fictional example. This exercise does not assess suitability
or write to the loan record. See [SIP lab](SIP.md).

## 5. Quality goals and evidence

| ID | Goal | Current evidence or limit |
|---|---|---|
| NFR-1 | Aim to start reply audio within 2 seconds in the browser and 2.5 seconds by phone for 95% of turns. Measure from the end of speech. | A historical phone run on 30 November had a median of 1.35 seconds over 38 turns. This does not establish the 95th percentile or V2 latency. See [build log](BUILD_LOG.md). |
| NFR-2 | Demonstrate the core flow without service credentials. | Typing, text guide, examples and lab support this. Live speech requires providers. |
| NFR-3 | Aim for zero false passes on labelled critical facts. | `python -m eval.run_eval` reports 71 correct checks across 53 synthetic phrases, zero false positives and zero false negatives. This tests selected text and the first loan. It excludes live recognition and decision safety. |
| NFR-4 | Keep follow-up separate from choice. | Withhold agreement on a reported demand, missing privacy check or recognised unpriced payment question. Other open questions and missed facts still require follow-up even after a yes. Clear requires all five facts, agreement and no open flags or questions. It confers no approval. |
| NFR-5 | Keep model output away from grades and consent. | Only a known topic can be selected. Application code supplies the words and figures. The selection can still be irrelevant. |
| NFR-6 | Minimise disclosure. | Queue summaries omit speech. Logs suppress selected provider output. Operators, downloads, in-memory records, browser storage, vendors and optional recordings still require protection. |
| NFR-7 | Keep credentials out of responses, URLs and application logs. | Use environment configuration and header or body access codes. Shared codes and browser cookies do not provide named users or role separation. |
| NFR-8 | Detect changes to records and signed summaries. | A recomputed chain alone can be forged. Receipt trust depends on the signing key. The default temporary key changes on restart. |
| NFR-9 | Bound live service use and data retention. | Session, queue and call limits are per process. Storage and access controls need replacement before a distributed deployment. |
| NFR-10 | Limit stalls and avoid accepting clipped turns. | Voice turns run in a worker thread, optional model calls time out and speech errors can trigger retry or exit. A dropped connection may prevent record delivery. |

## 6. Alternatives and evaluation plan

[Leegality](https://www.leegality.com/rbi-key-fact-statement) markets local-language KFS delivery
and acknowledgement. [Hello Ujjivan](https://www.ujjivansfb.bank.in/hello-ujjivan-mobile-banking)
offers voice-guided mobile banking. [YuVerse](https://www.yuverse.ai/blog/how-voice-ai-assists-digital-lending-platforms-borrower-onboarding)
describes spoken KFS explanations. Public prototypes including [Samjha](https://github.com/Melvin0070/samjha)
and [Angootha Bole](https://github.com/Siddhanthguptaa/angootha-bole) also explore checking
understanding. These are self-descriptions. The useful comparison is whether targeted re-explanation,
a separate decision and a review queue improve outcomes over the lender's existing process.

For the first pilot, compare immediate and delayed recall using independent human review. Include
refusals, stops, dropped calls and unasked facts in the results. Count wrong answers given credit,
missed safety reports, unnecessary escalations, reviewer minutes and cost per completed check.
Investigate every unsafe acceptance before expanding. Show sample sizes by channel and language.
Test a revised explanation on fresh sessions before claiming improvement. No borrower impact,
repayment improvement or reduction in complaints has been established.

See the [trial plan](PILOT.md) for the handset rehearsal and wording experiment,
the [user stories](USER_STORIES.md) for individual journeys, the [roadmap](ROADMAP.md)
for pilot gates and the [technical design](HLD.md) for data flows. The [architecture](ARCHITECTURE.md)
and [issue log](../bugs.md) cover the implementation and its known limitations.
