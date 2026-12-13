# Samjho architecture

**A caller can explain every figure, refuse the loan and report a payment demand in one call.**
Samjho keeps the score, choice and need for review separate. Follow a fictional example below,
then trace [a phone turn](#what-happens-during-one-phone-turn) or see
[what survives a restart](#deployment-decisions).

[Practice modes](#practice-stays-separate) · [System design](HLD.md) · [Code and API contracts](LLD.md) · [Privacy](SECURITY.md)

## Follow one conversation

In sample A the lender offers Leela ₹50,000. After the ₹1,000 fee and ₹590 insurance, she
receives ₹48,410. She explains the deduction, payout, ₹1,095 instalment, weekly schedule and
₹56,940 total. The next question asks whether she is alone. She confirms she is.

```mermaid
flowchart TD
    A["Five facts correct"] --> B["Privacy confirmed"]
    B --> C["Caller refuses and reports a demand"]
    C --> D["Seal the full record"]
    D --> E["Understanding"]
    D --> F["Choice"]
    D --> G["Staff review"]
    E --> H["5/5 first and final"]
    F --> I["Declined"]
    G --> J["Protect the report"]
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef choice fill:#ffda94,color:#202317,stroke:#bf792c
    class D,H,I,J core
    class C choice
```

The three branches show how to read the same record. The **seal** is a short way to check
whether any recorded event has changed. In this example an explicit refusal
ends the conversation during the private question. Asking for another decision would ignore
the caller's answer. [Try the four replies by typing](../README.md#try-that-exact-conversation).

### A refusal with a report

> “I do not want this loan. The agent asked for five hundred rupees.”

[Session._hear](../app/flow.py) checks the payment report before handling the refusal.
It saves `HOLD_REVIEW` followed by `declined`, then adds `CALLBACK` as it closes. That
last flag asks a person to review the interruption. It grants no permission to call.

| Where to look | What survives |
|---|---|
| [Full record](LLD.md#9-ledger-verification-and-receipts) | Previous grades, original English reply, refusal and both case flags. Treat this file as sensitive. |
| [Signed receipt](../app/receipts.py) | When signing succeeds, the scores, declined decision, figures, seal and `review_needed: true` travel together. A refusal alone also sets this bit. The reason stays private. |
| [Review queue](LLD.md#10-review-and-improvements) | Staff can rehearse protecting the report while respecting the refusal. The hold takes priority. Neither a simple close nor redial matches the suggested step. |
| [Receipt checker](../web/proof.js) | After verification, try ₹1,100 for 52 weeks. The projection rises to ₹57,200, ₹260 above the signed total. This leaves the choice and review unchanged. |

The spoken instalment check allows 1% rounding. The browser compares whole rupees exactly.
It cannot establish what anyone collected. The reviewer can inspect flags, while the receipt
holder sees only whether review was needed at close.

## Practice stays separate

Only a **live test** attempts to add the finished conversation to Review. The nine examples
there come from a separate startup import. Playing a story again cannot inflate those counts.

```mermaid
flowchart LR
    A["Guide"] --> B["Fixed loan answers"] --> C["Audio and calendar"]
    D["SIP lab"] --> E["Fictional prices"] --> F["Chart and quiz"]
    G["Story endings"] --> H["Scripted sessions"] --> I["Optional sample receipt"]
    J["Reply lab"] --> K["Paired sessions"] --> L["Compare choices"]
    M["Live test"] --> N["Seal the session"] --> O["Review queue"]
    P["Startup examples"] -->|Synthetic rows| O
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    class M,N,O core
```

| Mode | What the user can change | Where it ends |
|---|---|---|
| [Guide](../app/guide.py) | Select a statement and ask a question. Fixed topics use statement figures and a text hash selects bundled audio. | The weekly budget slider stays on the device. Unsupported terms stay unknown. |
| [SIP lab](SIP.md) | Type a command with the current plan, or open a fresh plan by mic. Compare two price paths and a budget. | The chart, spoken explanations and two-question exercise have no loan ledger. A voice plan lasts until the socket closes. |
| [Story](../web/story.js) | Scroll silently through a cover and three chapters in English, Hindi or Malayalam. Play two guide chapters and compare fixed endings. | Both endings can produce a synthetic receipt. Opening one leaves the live Stage receipt intact. |
| [Reply lab](../app/challenge.py) | Replay the same five correct checks twice. Change the last answer, then add a follow-up if the session is still open. | The trial returns structured results. It discards the sessions and withholds the transcript and receipt. |

In a [live test](../app/sessions.py), typing, microphone audio and phone calls use the same
session rules for the selected language. Both samples work on all three channels. A
[checked custom statement](LLD.md#2-statement-selection-and-eligibility) works by typing or phone
in Hindi and English. These languages accept several facts in one answer. Malayalam beta asks
one at a time. Both implementations preserve the first and latest grades. An ordinary final
prompt allows a recap without deciding.

## What happens during one phone turn

Now suppose Leela first reported ₹50,000 in hand. Asked again, she answers **₹48,410**.
After [Twilio connects the call](LLD.md#8-phone-access-and-limits), Pipecat coordinates the
audio, Sarvam converts speech to text and back, and the session applies the rules.
Stage is the operator's screen. Its watch socket carries updates separately from the audio.

```mermaid
sequenceDiagram
    participant B as Leela
    participant V as Pipecat
    participant A as Sarvam
    participant S as Session
    participant O as Stage
    B->>V: Answer via Twilio
    V->>A: Speech audio
    A-->>V: Transcript
    V->>S: Completed turn, 48410
    S->>S: Check cash and keep first miss
    S-->>V: Updated grade and next prompt
    V-->>O: Events via watch socket
    V->>A: Prompt text
    A-->>V: Synthesised audio
    V-->>B: Next question via Twilio
```

If the other four answers were correct, Stage now shows **4/5 first, 5/5 after**. The next
question checks privacy. [Brain._emit](../app/voice.py) publishes events before requesting
speech, so the operator can see that question before the caller hears it.

| If the turn changes | What follows |
|---|---|
| A reply arrives early | The worker waits for interrupted work to finish. It can recheck an early yes or confirm privacy again. An explicit loan refusal remains actionable. |
| The caller asks a question | Optional Gemini can match an unfamiliar Hindi or English question to a topic. It receives the question without a separate loan statement. App code supplies the answer and owns every grade and decision. |
| The caller makes a decision | The session seals the record, attempts signing and attempts to save a review copy. The watch socket can receive the record and optional receipt even before closing audio plays. |
| The connection fails | A detected drop can seal an active call as `incomplete`. A broken socket can lose the final screen. A process crash can prevent sealing altogether. |

[Voice timing and recovery](LLD.md#7-speech-worker-and-failure-handling) · [How the correction is graded](LLD.md#3-number-parsing-assignment-and-grading)

## Boundaries worth defending

| Boundary | Current protection | Remaining limit |
|---|---|---|
| Speech to numbers | Explicit amounts, tolerances, targeted questions and repeat requests | A fluent but incorrect transcription can still fool a deterministic check. |
| Understanding to choice | Independent final question, renewed privacy check before repetition and withheld agreement for unresolved safety checks | Phrase matching cannot identify the speaker or prove freedom from pressure. |
| Browser to server | Signed HttpOnly viewer cookie, same-origin checks and bounded payloads | A browser session cannot identify a borrower. The optional operator code grants broad review access. |
| Record to receipt | SHA-256 chain plus an Ed25519 signature over a reduced summary, the need for review at close and the final seal | A verifier needs an independently trusted issuer key. No signature proves that speech was heard correctly. |
| Review to rehearsal | The selected fact can open two sample A explanations. Only local practice tallies and cost estimates are used. | [Rehearsal](PILOT.md) does not track delayed outcomes. |
| Review to action | Verify the original chain and selected seal before testing a proposed step. Optional [local recovery](RECOVERY.md) keeps encrypted instructions. | No staff dispatch, role enforcement or durable full case storage. Recovery cannot restore the queue. |

## Deployment decisions

One FastAPI worker owns the active state. Two workers could disagree about who can finish a
call or see a record. A restart has different effects on each copy.

| Location | After a worker restart |
|---|---|
| Process memory | Live sessions, loan tokens, call reservations, limits, watch channels and live review rows disappear. The viewer secret changes. Startup recreates the synthetic rows. |
| Browser or exported file | A saved receipt can still verify against the original trusted public key. The default temporary key changes. A configured issuer key can preserve continuity. |
| Optional local storage | [Encrypted instructions](RECOVERY.md) can survive on retained storage. They cannot rebuild the queue. Consented recordings have a separate lifecycle. |

Before a pilot, the system needs shared state, authenticated roles, separate key custody,
retention and rotation rules, incident recovery, and consented tests across languages and noise levels.

Read [the user stories](USER_STORIES.md), [test guide](TESTING.md), [build history](BUILD_LOG.md)
and [bug register](../bugs.md) for how to check these decisions.
