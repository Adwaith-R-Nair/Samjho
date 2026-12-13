# Samjho architecture

**What did she understand? What did she choose? Does someone need to act?**
Samjho keeps three answers. A borrower can explain five facts, decline the loan and report a
payment demand in the same conversation. The [HLD](HLD.md) covers components and trade-offs.
The [LLD](LLD.md) covers wire formats, recognition rules and limits.

## Follow one conversation

```mermaid
flowchart TD
    K["Built-in loan or checked statement"] --> F
    T["Typed reply"] --> F
    B["Mic or phone"] --> V["Pipecat and Sarvam"]
    V --> F["Session in the selected language"]
    F --> D["Explain and check five facts"]
    D -->|Miss| A["Explain the gap"]
    A --> D
    D --> P["Privacy check and choice"]
    D -->|Early refusal or drop| R
    P --> R["Seal the ledger and summary"]
    R --> E["Sign a reduced receipt if available"]
    E --> C["Verify in browser and compare a quote"]
    R --> Q["Live test review queue"]
    Q --> U["Check a proposed staff step"]
    Q --> M["Count misses by fact"]
    Q -.-> H["Optional encrypted handoff"]
```

The two sample loans work on all three channels. A custom statement must pass arithmetic and
language checks before use. Only Hindi and English typing and phone calls accept it.
If the call drops, the worker tries to seal an incomplete record. A process crash can prevent this.

### A refusal with a report

Imagine a synthetic English session on sample A. After five correct facts and a privacy check,
the caller says “I do not want this loan. The agent asked for five hundred rupees.”

| Where to look | What survives |
|---|---|
| Full record | The previous grades, original reply, refusal, `HOLD_REVIEW` and `CALLBACK`. Treat this record as sensitive. The callback flag grants no permission to call. |
| Signed receipt | The score, declined decision, figures, seal and `review_needed: true`. A refusal alone also sets this bit. The receipt omits the reason. |
| Review queue | The hold takes priority. Staff can rehearse protecting the report while respecting the refusal. Neither a simple close nor redial matches that instruction. |
| Receipt checker | If verification succeeds, enter ₹1,100. The signed ₹1,095 over 52 weeks totals ₹56,940. The new quote projects ₹57,200. Comparing the ₹260 difference leaves the refusal and review untouched. |

The spoken instalment check allows 1% rounding. The browser compares whole rupees exactly.
It cannot establish what anyone collected. The reviewer can inspect flags, while the receipt
holder sees only whether review was needed at close.

## Practice stays separate

**Story.** Scroll through a cover and three chapters in English, Hindi or Malayalam. A scroll
does not start playback. At the root, two narrated chapters use the guide and a third uses separate fixed
synthetic sessions. Both scripted outcomes can include signed receipts. The browser can open
one for verification without replacing its Stage receipt. Synthetic stories bypass the review queue.

**Guide.** Pick a statement and ask a question. The application classifies it into a small set
of topics, reads the statement and serves a fixed response. A content hash associates an answer
with its bundled audio. The weekly comparison uses a slider value that stays on the device.
Unsupported terms stay unknown. No case, agreement or loan recommendation can be created here.

**[SIP lab](SIP.md).** Practice uses fictional prices in a separate handler. Text carries the
current plan with each request. A browser voice connection owns a fresh plan until it closes.
The calculator and the two-question exercise have no path into the loan ledger.

```mermaid
flowchart LR
    T["Typed command + plan"] --> P["SIP practice rules"]
    V["Browser mic"] --> S["Sarvam recognition"] --> P
    P --> C["Two price paths and a monthly budget"]
    C --> D["Values and explanation"]
    D --> G["Interactive chart and captions"]
    D --> A["Spoken reply when mic is active"]
```

**Reply lab.** Replay the same successful checks twice, then compare two last replies. A trial
may continue for one more answer. Synthetic sessions are discarded. Only structured results are
shown for unscripted replies. The lab never becomes a live application.

**Live test.** A session owns a specific loan, language and event ledger. Browser typing,
microphone audio and outbound phone calls feed the same selected session implementation.
Hindi and English allow several facts in one utterance. Malayalam beta asks one at a time on
the two built-in examples. Each implementation preserves the first grade and latest grade.
At the final prompt, the borrower can request the figures again without making a decision.

## What happens during one phone turn

```mermaid
sequenceDiagram
    participant B as Borrower
    participant V as Voice worker
    participant S as Session
    participant R as Evidence
    participant O as Operator
    B->>V: Spoken answer over Twilio
    V->>V: Detect turn and transcribe with Sarvam
    alt Early reply to a sensitive prompt
        V->>S: Check whether the prompt had started
        S-->>V: Request clarification if ambiguous
    else Ordinary turn
        V->>S: One finished transcript
        S->>S: Apply rules for the current question
    end
    alt Session stays open
        S-->>V: Events and next prompt
        V-->>O: Events through the watch socket
        V-->>B: Synthesised response
    else Session closes
        S->>R: Seal the ledger and summary
        R->>R: Attempt signing and queue insertion separately
        S-->>V: Final events
        V-->>O: Record and optional receipt
        V-->>B: Closing response if still connected
    end
```

The operator subscribes on a different socket from the phone audio. A watch screen can update
before playback. No event proves the caller heard the question. The worker can recheck an early
yes, and a clear loan refusal can still end the session.

The question-answer model is optional and limited to parts of Hindi and English conversations.
It cannot choose a grade or decision. Voice workers process completed turns in order. A lost speech
connection can prevent delivery of the final screen even when the server has sealed the session.
A review callback is a request for a human, never an automatic second call.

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

One FastAPI worker owns typed sessions, call reservations, rate limits, the review queue, and
temporary browser identity and signing keys. A restart resets process state. Persist the issuer
key explicitly for continuity of receipt verification. A production deployment would need shared
state, authenticated roles, separate key custody, audit retention and rotation, incident recovery,
and consented language and noise testing before horizontal scaling.

Read [the user stories](USER_STORIES.md), [test guide](TESTING.md), [build history](BUILD_LOG.md)
and [bug register](../bugs.md) for how to check these decisions.
