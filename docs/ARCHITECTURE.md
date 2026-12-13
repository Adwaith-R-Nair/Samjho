# Samjho architecture

**The central design choice is to separate a rehearsal, a person's answers and the decision.**
An explanation can change what the borrower knows. It cannot turn five correct numbers into
a yes. The [HLD](HLD.md) covers components and trade-offs. The [LLD](LLD.md) covers wire
formats, recognition rules and limits.

## Paths through a sample loan

```mermaid
flowchart LR
    K["Two sample statements"] --> G["Loan guide"]
    K --> L["Synthetic reply lab"]
    K --> F["Session factory"]
    T["Typed statement"] --> V{"Figures reconcile?"}
    V -->|No| X["Explain the mismatch"]
    V -->|Yes| F
    Home["Interactive story"] --> G
    Home --> Fixed["Server-owned synthetic endings"]
    Fixed --> F
    G --> B["Compare weeks and calendar months locally"]
    G --> A["Fixed explanations"]
    L --> S["Synthetic comparison only"]
    F --> D["Teach and check"]
    D --> P["Privacy and choice"]
    D -->|Interrupted| I["Incomplete"]
    P --> R["Seal record"]
    I --> R
    R --> E["Signed summary"]
    R -->|Live tests only| Q["Bounded review queue"]
    Q --> Triage["Check a proposed staff step"]
    Q -. optional .-> Recovery["Encrypted local instructions at close"]
    E --> C["Local signature check"]
    Q --> M["Per-fact improvement counts"]
```

**Story.** At the root, two narrated chapters use the guide and a third uses separate fixed
synthetic sessions. Both scripted outcomes can include signed receipts. The browser can open
one for verification without replacing its Stage receipt. Synthetic stories bypass the review queue.

**Guide.** Pick a statement and ask a question. The application classifies it into a small set
of topics, reads the statement and serves a fixed response. A content hash associates an answer
with its bundled audio. The weekly comparison uses a slider value that stays on the device.
Unsupported terms stay unknown. No case, agreement or loan recommendation can be created here.

**Reply lab.** Replay the same successful checks twice, then compare two last replies. A trial
may continue for one more answer. Synthetic sessions are discarded. Only structured results are
shown for unscripted replies. The lab never becomes a live application.

**Conversation.** A session owns a specific loan, language and event ledger. Browser typing,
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
    participant R as Record and review
    participant O as Operator
    B->>V: Spoken answer over Twilio
    V->>V: Detect turn and transcribe with Sarvam
    V->>S: One finished transcript
    S->>S: Interpret the current question and check facts
    alt Correction needed
        S-->>V: Explain the missed fact and ask again
        V-->>B: Synthesised response
        V-->>O: Fact and state events
    else Decision reached or session abandoned
        S->>R: Seal the event chain and summary
        R->>R: Sign a reduced receipt when possible
        S-->>V: Final events
        V-->>O: Record and optional receipt
        V-->>B: Closing response if still connected
    end
```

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
| Review to action | Figure-level counts and limited case summaries, no automatic approval | There is no staffed escalation service or durable case storage. |

## Deployment decisions

One FastAPI worker owns typed sessions, call reservations, rate limits, the review queue, and
temporary browser identity and signing keys. A restart resets process state. Persist the issuer
key explicitly for continuity of receipt verification. A production deployment would need shared
state, authenticated roles, separate key custody, audit retention and rotation, incident recovery,
and consented language and noise testing before horizontal scaling.

Read [the user stories](USER_STORIES.md), [test guide](TESTING.md), [build history](BUILD_LOG.md)
and [bug register](../bugs.md) for how to check these decisions.
