# Samjho bug register

**A borrower can get 5/5, refuse the loan and still need confidential review.** An earlier
build lost a report of a ₹500 demand. The example below walks through the fix and the
automated tests that guard against the same mistake.

[Worked example](#follow-a-payment-report) · [Fixed issues B01 to B18](#fixed-and-covered) ·
[Independent review B19 to B38](#independent-review-fixes) · [Open risks](#open-risks) ·
[Test guide](docs/TESTING.md) · [Build history](docs/BUILD_LOG.md)

Updated 13 December 2026. Evidence is synthetic unless an entry explicitly refers to earlier
testing. A regression test repeats a known failure with a specified expected result. Passing
that test leaves unfamiliar phrasing, devices and speakers to check separately.

## Follow a payment report

In sample B, ₹685 is a scheduled weekly payment. A request for ₹500 outside the terms needs
different handling. At the private question the fictional caller says “The agent asked for
five hundred rupees.” The earlier rule could miss the report because she never said “extra”.

```mermaid
flowchart TD
    A["Sample B · Five facts correct and privacy confirmed"] --> B["Caller reports a separate ₹500 demand"]
    B --> C["Keep one confidential review flag"]
    C --> D{"What does the caller say next?"}
    D -->|No| E["Record the refusal"]
    D -->|Yes| F["Withhold agreement"]
    E --> G["Keep the report private · No contact"]
    F --> G
    classDef keep fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef check fill:#ffda94,color:#202317,stroke:#bf792c
    class E,F,G keep
    class C,D check
```

The [payment tests](tests/test_private_demand_amount.py) check both outcomes. In either
case the score stays 5/5, the receipt shows `review_needed` and the staff step is `protect`.
The receipt omits the report. As a control, “The agent asked for 685 every week” alone
must leave the confidential flag unset.

```sh
python -m pytest -q tests/test_private_demand_amount.py tests/test_handoff.py
```

## Find a failure by symptom

| Symptom | Start here | Check the result |
|---|---|---|
| A hesitant or coached yes was accepted | B01, B06, B22, B37 and B38 | [Final choice tests](tests/test_choice_consistency.py) |
| The right number counted for the wrong fact | B05, B19, B20 and B35 | [Fact context](tests/test_fact_context.py) and [spoken precision](tests/test_spoken_precision.py) |
| Someone else heard a private question | B07, B22, B30 and B32 | [Interrupted turns](tests/test_voice_recovery.py) |
| The browser loaded but typing failed | B09 and the hosted origin fix below | [Hosted checks](docs/TESTING.md#check-the-public-build) |
| The microphone stayed on or the call went silent | B12, B13, B18, B32 and B33 | [Device checks](docs/TESTING.md#device-rehearsal) and [handset rehearsal](docs/TESTING.md#real-phone-rehearsal) |
| A receipt and a review case disagreed | B03, B15, B16 and B31 | [Receipt checks](tests/test_review_receipts.py) and [recovery limits](docs/RECOVERY.md#read-the-result) |

## Fixed and covered

### Browser and layout

| What went wrong | What changed | How to check |
|---|---|---|
| The paused payment scene could appear visible before the motion preference event arrived. | A CSS media query hides the layer immediately. The browser test separately waits for JavaScript to stop drawing. | [Toggle reduced motion](scripts/browser_smoke.cjs) while paused. |
| At 320 pixels the header ran three pixels wide. Tab skipped expanded mobile links, and the first English selection opened Hindi. | Shrink the small wordmark, move focus into the open menu and synchronise language at startup and on changes. | Check the narrow menu, Tab, Escape and all three language choices. |
| A delayed guide response or a missing MP3 disrupted the story. | Cancel stale requests, offer a retry and retain readable captions. | [Switch chapters during a delay](docs/TESTING.md#illustrated-story). Old audio stays stopped. Blocking playback leaves text and controls usable. |
| Month cost and remaining funds crowded each other on small screens. | Stack the figures and show the first uncovered date. | Reach every month by keyboard. Checked in Chrome down to 320 pixels. |

### Session, privacy and voice

| ID | What went wrong | Cause and fix | Regression evidence |
|---|---|---|---|
| B01 | A refusal or request for time could become a yes. | A positive word could outweigh the rest of the sentence. Process refusals, delay, pressure and conditions first. Require a recognised personal answer. | [Choice](tests/test_choice_v2.py), [flow](tests/test_flow.py) |
| B02 | A borrower who gave the facts before saying “next” had to repeat them. | The explanation step waited for a transition word. Accept a substantive early answer while keeping acknowledgements out of grading. | [Flow](tests/test_flow.py) |
| B03 | An untouched record could fail after a browser download. | JSON round trips can drop the decimal on a whole-second time. The ledger avoids that representation when appending. | [Ledger](tests/test_flow.py), [loan round trips](tests/test_loans.py) |
| B04 | A shared network ran out of demo calls quickly. | The original per-network cap was fixed. Read bounded limits at desk startup while keeping consent, redial, daily and concurrency checks. | [Phone](tests/test_phone.py) |
| B05 | Fillers consumed correction attempts, and a passing mention of next week could earn a schedule check. | Separate empty turns from real corrections. Require schedule evidence in context and ask again about competing numbers. | [Off-script](tests/test_offscript.py), [flow](tests/test_flow.py) |
| B06 | “I was told to say yes” could be treated as agreement. | The old pattern recognised only some active instructions. Added passive, reported and imperative forms, including Hindi and mixed speech. Ask for a personal answer and refer repeated pressure. | [Choice](tests/test_choice_v2.py), [reply lab](tests/test_challenge.py) |
| B07 | “I'm not really alone” could trigger the private question. | The positive substring won before uncertainty was resolved. Require confirmation of privacy. Preserve genuine “no one else” answers. | [Privacy](tests/test_privacy.py) |
| B08 | A pasted refusal could be lost at the end of a long reply. | Silent truncation changed meaning. Bound whole requests, reject an oversized reply before advancing the session and keep the input editable. | [Privacy](tests/test_privacy.py), [V2 channels](tests/test_v2_channels.py) |
| B09 | Knowing a session or watch ID could let another browser participate. | Bind typed turns, call watching and hang-up to the signed browser identity that started them. Reject disallowed origins. | [Privacy](tests/test_privacy.py) |
| B10 | Turning recording off did not protect existing demo playback. | Separate recording and playback permissions. Require loopback and an explicit separate directory. Do not save in the web root or include replay directories in the image. | [Replay](tests/test_replay.py), [static files](tests/test_v2_privacy.py) |
| B11 | A correct spoken Malayalam correction was missed. | Live synthetic transcription inserted a full stop before the rupee unit. Allow this narrow token boundary. Keep decimal, ambiguous and competing amounts ungraded. | [Malayalam](tests/test_malayalam.py), two subsequent full synthetic runs |
| B12 | A speech socket failure left the conversation silent. | The SDK could emit thousands of errors without stopping. Close on a lost connection, cap repeated failures, discard an uncertain turn and ask again after an isolated transient error. | [Voice failure](tests/test_voice_failure.py) |
| B13 | A pre-start cancellation could miss the phone hang-up request. | A cancel frame could stop before reaching the serializer. Reuse its guarded hang-up path on failed startup. Carrier delivery remains unverified. | [Mocked phone worker](tests/test_voice_failure.py) |
| B14 | Provider diagnostics could include raw speech and request metadata. | Suppress noisy SDK channels, strip client and query data from selected Uvicorn logs and log only safe failure information. | [Logging](tests/test_voice_logging.py) |
| B15 | Rebuilding a hash chain after changing the decision produced an internally consistent copy. | Issue an Ed25519 receipt binding the decision, loan figures and original seal. Verify it with a separately trusted public key. The legacy chain check alone still tests internal consistency only. | [Receipts](tests/test_receipts.py) |
| B16 | A signing seed supplied only in local settings could be read too late. | Configure the issuer once after settings load. The standalone verifier never needs signing secrets. Isolate test configuration before imports. | [Issuer startup](tests/test_receipts.py) |
| B17 | A changed final question tripped the spoken-script checksum. | The neutral yes, no, later and recap prompt deliberately changed the script. Reinstating only the old prompt reproduced the original digest. Updated the expected digest and tested read-back separately. | [Wording](tests/test_loans.py), [guide](tests/test_guide.py) |
| B18 | A microphone request could continue opening after cancellation. | Tie the permission result to the initiating audio context. Stop late tracks and discard stale worklet completion. | [Browser test](scripts/browser_smoke.cjs) and [permission checks](docs/TESTING.md) |

## Independent review fixes

| ID | Failure and cause | Fix and evidence |
|---|---|---|
| B19 | Every other week, twice weekly and negated schedules could match a weak weekly cue. | Parse the modifier first. Exclude unclear periods from the fallback. Check obvious contradictions in a stated term. [Schedule checks](tests/test_frequency_safety.py) |
| B20 | A denied figure or an explicitly labelled repayment could count as cash received. | Exclude prefix negation and keep the speaker's explicit role ahead of amount proximity. [Amount checks](tests/test_amount_safety.py) |
| B21 | “No, but he threatened me” could be cleared. A complete denial could trigger a false report. | Require a whole denial and preserve reports across stopping, interruption and a later denial. [Private checks](tests/test_private_safety.py) |
| B22 | Someone joining mid-answer could hear the private prompt again. A held or skipped case could produce a signed yes. | Reconfirm privacy on a repeat. Withhold agreement while preserving explicit refusal. Suppress automatic and requested read-back on a known shared phone. [Decision and interruption checks](tests/test_judge_scenarios.py) |
| B23 | Silence prompted a presence question whose yes could count as a decision. The voice also promised calls or referrals the demo could not make. | Use task-specific prompts and explain the limits of local review. Recognised wrong recipients end without a recap. [Spoken checks](tests/test_demo_promises.py) |
| B24 | A bounce charge was answered as a processing fee, a proposed catch-up as a total, and an incorrect equation as just an instalment. | Keep unsupported payment terms unresolved. Compare total repayments to both sanction and cash received. [Question checks](tests/test_judge_scenarios.py) |
| B25 | A request to stop at the opening could lead to another prompt. Two clear personal choices and an overnight deferral needed a repeat. | Honour an opening stop and expand full positive phrases and time requests with negative controls. [New wording checks](tests/test_judge_scenarios.py) |
| B26 | A generated Malayalam instalment came back with digits, a native thousands linker and a pause. The unrecognised form caused following answers to arrive at the wrong question. | Read a whole round thousand with the mandatory linker and one whole remainder. Plain decimal points and competing figures still fail. Add phase and grade diagnostics without transcripts. [Parser checks](tests/test_malayalam.py) and [diagnostics](tests/test_pilot_diagnostics.py) |
| B27 | The walkthrough started a long exchange at the bottom. The outcome hid the focused control. | Show examples from the start, keep live captions at the end and move focus to the decision when the active controls disappear. [Browser checks](scripts/browser_smoke.cjs) |
| B28 | A pause after the Malayalam cash label hid a wrong amount. A space inside the weekly phrase then led the rehearsal to stop at three facts. | Accept a single stop after the hand label and an optional word boundary in the weekly answer. Require a whole answer and keep contradictory, negative and fractional examples open. [Synthetic full-session checks](tests/test_malayalam.py) passed offline. Live confirmation is pending. |
| B29 | Asking about a missed-payment fine or a replacement date could result in a clear case after a yes. | Interpret missed costs and timing together. Preserve refusals and known prices. [Payment questions](tests/test_payment_questions.py) |
| B30 | A new listener at the decision, forced agreement and requests to decide later could get a generic prompt or an ambiguous stop. | Stop discreetly, retain a separate decision and recognise explicit requests for time. [Final choice tests](tests/test_recheck_choice.py) |
| B31 | The queue could require review even when a receipt showed 5/5 and agreement. A caller inside the app could supply different loan terms under the same ID for signing. | Rebuild figures from the sealed record. Require matching terms and sign the queue rule at close. Keep schema 1 readable without a status. [Compatibility and integrity checks](tests/test_review_receipts.py) |
| B32 | An interrupted worker could repeat a private question after a listener arrived, accept a reply to an unheard prompt, lose the sealed refusal or stay silent after noise. | Discard stale private speech, recheck privacy, deliver the finished decision once and rearm idle reminders. [Worker checks](tests/test_voice_recovery.py) |
| B33 | A failed browser connection could leave the mic running or an old callback could close a replacement session. | Stop on missing audio or lost device. Scope callbacks to one connection and release both audio and input. [Browser tests](tests/browser_voice.test.cjs) |
| B34 | Four indirect payment requests could end clear after a yes. Two late listener disclosures led to spoken recaps. A delayed transfer question got the weekly figure. | Retain a demand before stopping, protect a newly shared call and leave missing settlement costs open. [Payment reports](tests/test_reporting_phrases.py) and [listener checks](tests/test_recheck_choice.py) |
| B35 | Seven incorrect answers in a fresh review reached 5/5 by quoting the right figure in the wrong context or changing the schedule. | Recheck fractions, ownership, extra charges and changing schedules. Preserve explicit corrections and separate component amounts. [Fact context](tests/test_fact_context.py) |
| B36 | A question about a short payout could be interpreted as a missed payment. | Separate short deposits from delayed settlements in the guide and fixed answers. [Payout checks](tests/test_wording.py) |
| B37 | Coaching followed by a yes could produce a clear signed decision. An affordability concern could override a no. | Carry the first concern forward, remove the suggested affirmative wording, retain both a refusal and a review flag, and check the signed result. [Choice consistency](tests/test_choice_consistency.py) |
| B38 | Additional listener, side payment and pressure wording could evade checks. | Extend listener and personal payment cues. Require review after unclassified longer statements or unresolved conditions, with a risk of extra referrals. [Follow-up controls](tests/test_choice_consistency.py) |

## Open risks

| Risk | Current response | What would close it |
|---|---|---|
| A correct-looking transcript may misrepresent speech or pressure. | Recheck unclear answers, preserve refusal and keep human review independent. | Consented native-speaker, noise, device and dialect tests with independent labels. |
| Browser and real phone paths may behave differently. | Synthetic 16 kHz runs and offline 8 kHz transport tests. | A consented end-to-end carrier rehearsal on the actual route and device. |
| Full records and temporary keys are local to the running server. | Label temporary keys and provide local verification. [Optional recovery](docs/RECOVERY.md) saves a staff instruction only. | Durable encrypted storage, role separation, retention policy and controlled key rotation. |
| Speech costs and network failures are external dependencies. | Limit concurrent workers, keep keyless paths and phone quotas. | Enforce provider spend caps, availability alerts and per-user controls at the deployment boundary. |
| The current Python run reports 13 upstream warnings. | The [test results](docs/TESTING.md#choose-a-check) include these warnings. Silero still loads and simulated worker tests run. | Check the warnings against supported dependency versions and validate a compatible Pipecat upgrade. |

## An isolated word was unreliable in the spoken practice exercise

The generated voice test reached the five-payment question but an isolated “Short” could
repeat it. The prompt now offers distinct longer phrases. A missed reply must never be
counted as correct. The [payment tests](tests/test_payment_month.py) check both predicted
balances. The [speech rehearsal](docs/TESTING.md#apply-the-weekly-payment) checks the audio turns.

## Early speech, missing prompts and lost changes of mind

A reply could arrive before the caller heard the choice. Missing carrier writes could
disappear inside the SDK. A failed hangup consumed the retry handle. Check playback state,
bound writes and wait for the first audio. Preserve a direct refusal, clarify a negative
that belongs to the previous question, and retire a hangup handle only on success or teardown.

A later correct total could conceal a revised, incorrect schedule. A short refusal,
coaching or private payment could disappear on a later yes. Recheck the contradicted
fact and carry unresolved statements forward. An assertion caught an extra callback on
a private threat. Keep the confidential hold. Another check found that “feels” matched
the substring “fee”. The guide and fixed answer now match the complete word.
See [early reports](tests/test_early_report.py), [changed answers](tests/test_changed_answer.py),
[handset playback](tests/test_handset_playout.py) and [hang-up](tests/test_handset_hangup.py).

## 13 December 2026 | A request for a sum during the private question

On the second fictional loan, “The agent asked for five hundred rupees” could be missed.
A later “no” was then treated as a denial of extra money and “yes” could close as clear.
The private question now checks direct requests for amounts alongside other reports.
The initial filter also hid a second report after a denial and a threat beside a routine
fee. Preserve these separately and retain a later refusal. Added positive and negative
examples in the [payment tests](tests/test_private_demand_amount.py). Unfamiliar speech can still be missed.

## 13 December 2026 | The page opened but the first reply failed

After deployment, the public pages and 68 audio files matched the repository. In Chrome,
the story and typed conversation both failed to start. The guide and text APIs returned
HTTP 403 for the service’s own HTTPS origin. The worker saw the last HTTP hop after TLS
termination. That also omitted Secure on a new viewer cookie.

Use HTTPS for the exact Railway public host in both the browser origin and cookie checks.
Keep local HTTP working and continue rejecting other origins. Added
[proxy regression tests](tests/test_hosted_origin.py) and a [hosted check](docs/TESTING.md#check-the-public-build)
that includes a real browser write. A health check alone missed the problem.

## 13 December 2026 | A joined number in live synthetic speech

A generated English voice on the hosted browser channel said the total with rounded numbers.
The recogniser joined two English number words as `fiftyseven`. The correct total failed,
so a later correction to cash still left only four matched facts. A refusal still closed
the session and the receipt verified.

Split an exact tens and unit pair into the same two tokens produced by the spaced form.
Leave other words intact and retain the source span. Added ten parser checks plus one full
[session regression](tests/test_hi_numbers.py). The same synthetic transcript now yields four
initial matches, five after the payout correction and a refusal. Recognition errors remain possible.

## 13 December 2026 | When a voice command gets split

- Generated English speech put a full stop after “Invest” and joined “Quiz me”. A Hindi answer
  came back as “ज़्यादा unit”. These legitimate variations triggered clarification. Normalised
  pauses after known command words, joined labels and specific mixed-script answers. Kept strict
  checks for decimal amounts, contradictions and ambiguous answers. Both seven-turn generated
  audio sequences then completed. [Reproduction](docs/TESTING.md#live-synthetic-speech)
- Asking to repeat could announce the default contribution after changing it. Voice now repeats
  the last generated reply, and text redisplays the answer. Exiting the quiz keeps practice open.
- Returning to a cached page could leave typing disabled after closing a mic. Page exit now
  sets the ended status. A browser test simulates leaving before mic permission arrives.
- At ₹204 a month, Dip held about 29.014987 units. Rounding twice showed 29.02. The chart now
  receives 29.01 directly from the exact fraction. The rupee value was already correct.

See [command recognition](tests/test_invest_commands.py), [SIP arithmetic](tests/test_sip_math.py)
and [the worked example](docs/SIP.md).

## 13 December 2026 | A real number in the wrong role

- A numeric allowlist could accept the sanctioned amount as the amount to repay. Both numbers
  belong to the same loan, so membership alone cannot protect a spoken answer. Removed generated
  answers from the conversation. Optional Gemini can now select one known topic. The app supplies
  all amounts, labels and wording. Added fixed repayment arithmetic for more Hindi follow-ups,
  with separate routes for named fees and insurance. A classifier can still misunderstand a topic.
- A close answer within the existing recall tolerance could receive exact praise. A rounded match
  now triggers an exact readback from the active statement. The receipt and score rules stay the same.
- Some natural Hindi replies to the Monday question triggered another prompt. The recheck now
  recognises inflections of next Monday and checks the whole reply for conflicts. A different day
  or a question cannot establish the interval.
- The cover could be played or clicked but had no vertical route through the story. Added native
  scroll sections, a visible scroll cue, language-specific controls and silent chapter entry.
  Reduced motion and missing WebGL keep a usable illustration and text.
- One hosted English SIP test missed the amount and quiz commands. The recogniser received loan
  vocabulary during practice. Added separate SIP word hints for each language. The same generated
  English test then passed locally. Real-world recognition remains variable.

## 13 December 2026 | Mixed checks and the last rupee

- A tint over the whole print hid the other four answers. Each check now has a band in the
  same print, including when reduced motion is on or WebGL fails. The private decision stays violet.
- A near answer could sound exact, especially in Malayalam. Separate the recall score from
  precision. Say “Almost correct”, read back the exact amount and show yellow. The review
  queue now labels a passing summary “In range”. Older replay events without expected
  amounts can only display the original assessment.
- A trailing Hindi “एक” could disappear from 29,001 without a currency suffix. Keep it after a
  multiplier at the end of the number. Test both sample statements with one rupee above and
  below each amount, in digits and words. See the [spoken checks](tests/test_spoken_precision.py),
  [Malayalam checks](tests/test_ml_precision.py) and [browser checks](scripts/browser_smoke.cjs).

## 13 December · The shrinking fingerprint jumped at the first chapter

The chapter switch changed the size and centre together. At smaller widths it could also
hide the artwork while the cover was moving. The print now follows the fraction of the
cover scrolled, in either direction. The number of ridges stays constant. Moving the language
control preserves the cover height on long translations. The [browser test](scripts/browser_smoke.cjs)
checks intermediate sizes, reversal and silent scrolling. Separate speaker colours and
opposite alignment also make the conversation easier to follow.

## 13 December · A question about extra cost was marked for review

“What is the reason for the additional ₹6,490?” got a generic handoff. The calculation for
sample A gives ₹6,940 above the offer. The answer now explains both bases for comparison
and asks again without scoring the question. Another test found that the Hindi delay
word `der` matched the end of “lender”. Word boundaries keep the two separate.
[Regression tests](tests/test_cost_explanations.py)

## 13 December · A silent mic, a misheard schedule and a repeated SIP prompt

A browser could report listening after capture stopped. The browser now detects missing
frames and offers a manual reconnect on the same session. An ambiguous privacy answer
gets a fresh yes or no prompt. Hindi recognition hints had favoured weekly phrasing.
Removed that hint and added a second schedule question. Synthetic speech reached a refusal
after a monthly correction and unclear privacy answer. [Mic tests](tests/browser_voice.test.cjs)
and [schedule tests](tests/test_voice_clarity.py) exercise the two layers separately.

SIP practice recognised “compare” but missed “can you compare them?” Supported English
and Hindi requests now tolerate conversational wording. An unsupported request gets
a shorter example. [SIP tests](tests/test_invest_conversation.py)

Phone audio stuttering remains unconfirmed in a controlled run. Browser results cannot
establish how quickly a handset plays the first or next packet.
