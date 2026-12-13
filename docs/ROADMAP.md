# Samjho roadmap

**13 December 2026.** A caller remembers ₹1,095 a week and hears a new quote of ₹1,100.
Today a reviewer can compare the two amounts in a browser. Could the caller check that
₹5 difference privately, by voice, on an ordinary phone?

V2 uses fictional statements. The next step is to rehearse the current conversation on a
physical phone. Caller-initiated checks and a lender pilot are proposals.

[Current scope](#what-runs-now) · [Phone rehearsal](#first-try-the-current-build-on-a-phone) · [Proposed voice check](#proposed-next-product-steps) · [Pilot decisions](#decisions-before-a-lender-pilot) · [Engineering backlog](#engineering-and-service-backlog) · [Release checks](#test-and-release-gates)

## What runs now

| Surface | Implemented | Limit |
|---|---|---|
| Conversation | `/stage` offers typing, browser mic and phone, a second sample loan, a checked weekly statement form, subtitles and per-fact explanations. `/` opens a three-chapter synthetic voice story. `/classic` retains the original interface. | Custom synthetic terms support Hindi and English typing or phone only. No scanned statements, document authentication or lender link. |
| Loan guide | `/guide` explains the samples, compares weekly payments against local weekly and monthly budgets and answers by text or configured mic. The 48 guide MP3s including the four versus five payment exercise have speed control and play offline with a local server. | A practice session has no decision, queue row or record. The slider only subtracts the weekly payment. |
| [SIP lab](SIP.md) | English, Hindi and Malayalam beta voice or text, two fictional price paths, a loss scenario, a quiz and a budget with four or five loan payments. | Browser only. No real investments, products, returns forecast or advice. |
| Lender rehearsal | Compare 20 spoken alternatives across five facts and two languages. Tally one random version per listener and estimate batch costs locally. | No confirmed partner, durable outcome tracking or retention measurement. See the [pilot method](PILOT.md). |
| Languages | Hindi and English support a free teach-back. Malayalam beta asks for one fact at a time using a limited number vocabulary and stricter agreement rule. | Test real audio and local phrasing independently before expanding each language. |
| Decision | Recognise questions, hesitation and safety concerns. Read the active terms again on a standalone request before a decision. `/lab` compares two endings with identical correct answers. | The lab is synthetic. Recognising some phrases cannot identify all pressure, ambiguous speech or transcription errors. |
| Evidence | Verify a record against its chain. At `/proof`, verify an Ed25519 receipt and compare a quoted amount with the exact signed weekly figure. An offline tool can also match the full record. | The temporary key changes on restart. The comparison projects a difference over the signed term. It cannot establish what anyone collected. |
| Review | `/lender` shows first misses, open questions and suggested next steps. A reviewer can test a proposed action against a sealed case. A refusal and a private report can coexist. | A rehearsal sends nothing. There are no staff assignments, restricted grievance accounts or completed referrals. The optional [recovery store](RECOVERY.md) retains only a limited instruction. |
| Privacy and reliability | Signed viewer cookies, review codes outside URLs, request limits, selected log filtering, local-only replay access and voice interruption handling. | No durable user accounts, multi-worker controls or production retention policy. Providers and exported files need separate safeguards. |

Nine synthetic examples run without speech keys in Hindi or English. Malayalam has its own walkthrough.
The queue loads the nine standard cases separately. Inspect the live-test and synthetic counts
independently. Seed data demonstrates the interface and must stay out of pilot metrics.

## First, try the current build on a phone

Start with the [handset rehearsal](PILOT.md#handset-rehearsal). Use a fictional loan and check
what the listener actually hears. Can they correct one amount, decline and finish without help?
Does a separate concern survive? Keep failed attempts in the count. Fix the first reproducible
failure and repeat the same task on the same channel. A successful typed session verifies only
part of that journey.

## Proposed next product steps

### Could the caller check a later quote?

The [current receipt checker](../web/proof.js) verifies a digital signature, then compares
whole rupees using the original number of weeks. The diagram shows a **proposed voice
exercise**. It assumes an invented statement, a trusted verification key and a private call.
The caller can stop at any point.

```mermaid
flowchart TD
    start["Caller asks to check a quote"] --> safe{"Safe to share verified terms?"}
    safe -->|No or unsure| stop["Stop before disclosing any terms"]
    safe -->|Yes| confirm["Read back the quoted amount for confirmation"]
    confirm --> schedule{"Amount confirmed and schedule unchanged?"}
    schedule -->|No or unsure| person["Leave the total open for a person"]
    schedule -->|Yes| compare["Explain the weekly and full-term difference"]
    classDef action fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef attention fill:#ffda94,color:#202317,stroke:#bf792c
    class compare action
    class stop,person attention
```

| Test on [sample A](PRD.md#where-does-the-money-go) | Expected explanation in the proposed exercise |
|---|---|
| ₹1,095 for 52 weeks | The weekly amount and total of ₹56,940 match. |
| ₹1,100 for 52 weeks | ₹5 more each week would add ₹260, bringing the total to ₹57,200. A projection cannot show what was collected. |
| Unconfirmed amount, new frequency or different term | Withhold the projection. The original 52 weeks may no longer apply. |
| Shared phone without privacy, wrong recipient or unverified statement | Stop without disclosing the loan. |

### What else needs testing?

1. **Follow a concern to resolution.** Give an independent reviewer a restricted case, a deadline
   and a way to record the outcome separately from the original choice. Test whether the caller
   can safely learn what happened. Keep a refusal closed. Never redial automatically.
2. **Improve the original explanation.** Use repeated first misses to pick one confusing sentence.
   Test another version with fresh listeners. Measure delayed recall, mistakes and reviewer effort
   before adopting it. The current practice tool measures immediate recall only.

Keep these experiments fictional until a partner can verify the statement version, maintain
independent signing keys, identify the caller and check privacy before revealing even the existence
of a loan. Include wrong recipients, lost phones, shared phones and unavailable keys in the tests.
Always offer a safe way to stop.

## Decisions before a lender pilot

| Stage | Work to complete | Evidence needed before expansion |
|---|---|---|
| 1. Choose a partner | Seek one branch of a non-banking microfinance lender (NBFC-MFI) and one weekly product. Involve operations, training, grievance handling and privacy leads. Map the existing explanation and acknowledgement. | A documented baseline, an agreed review owner, eligible volume and a safe alternative when speech or privacy is unavailable. |
| 2. Rehearse with invented cases | Validate the exact statement fields, local number words, regional accents, low-quality calls and ambiguous decisions. Include coached replies, cost concerns and interrupted sessions. | Independent human labels by language and channel. Investigate every unsafe acceptance or missed report. Repeat tests after each change. |
| 3. Establish safeguards | Agree data flows and permitted vendors. Add staff identity, case permissions, a confidential grievance route, secure storage, deletion, signing-key custody and incident response. | Test who can see reports, how a person withdraws permission, how to stop a call, what survives a restart and how old signatures verify. |
| 4. Run alongside existing checks | With partner clearance and participant permission, keep the lender's normal process in place. Include people who decline, stop or need another channel. | Measure who was offered the check, who started, who finished and who could recall each term later. Report missing data and review workload. |
| 5. Test one change | Use first misses to pick one explanation to rewrite. Compare it with the current wording on fresh, comparable sessions using independent follow-up. | Show numerators and denominators, uncertainty, adverse cases and any difference in delayed recall. A rise after prompting in the same session cannot establish the change worked. |

Before expanding, compare [cost per completed check](PILOT.md#what-it-costs) with the partner's current process. Include
unsuccessful calls, speech minutes, provider charges, training and reviewer time. Test a per-check
price with the buyer separately. Avoid payment linked to acceptance. Neither pricing nor willingness
to pay has been established.

## Engineering and service backlog

- **Escalation.** Keep sensitive reports with the grievance team. Assign callback and affordability
  follow-up separately, track acknowledgement and closure, and honour requests for privacy or time.
  Keep unresolved questions visible even when the final reply was positive.
- **Telephony.** Evaluate a local provider and caller identification. Retest echo, noisy links,
  interruptions and provider outages. Letting a caller interrupt browser speech requires echo
  handling. Measure the 95th percentile of reply time and count abandoned turns on each channel
  before making a latency promise.
- **Take-home summary.** Investigate whether a person wants a private copy in their language.
  Require a safe destination and separate permission before sending anything. There is no SMS delivery.
- **Statements.** Agree a versioned input and authenticated source with the lender before connecting
  a loan system. Extend the arithmetic and grade tests for new schedules, irregular final payments,
  insurance and fees before accepting them.
- **Scale.** Replace process-local queues, counters, viewer secrets and call coordination with
  durable scoped services. Define retention and auditable access, isolate lenders, plan key
  rotation and test failures during handoff before running multiple workers.
- **Languages.** Complete Malayalam validation first. Select additional languages with the partner.
  Each needs native review, separate parsing and speech tests, question coverage and decision checks.

## Test and release gates

| Check | What it establishes |
|---|---|
| `python -m pytest -q` in the project environment | The Python suite covers **3,825 tests**. Simulated phone calls still need a separate handset rehearsal. |
| `python -m eval.run_eval` | 71 fact checks on 53 written examples for sample A. Giving credit to a wrong answer fails the evaluation. Keep separate unseen examples for new languages and noisy speech. |
| [Browser and Node checks](TESTING.md) | Check both loan comparisons. Verify changing a receipt copy hides the calculation until the original verifies again. |

Use only invented data in the repository and demonstration. Keep private recordings out.

The [build log](BUILD_LOG.md) records the earlier work from 27 to 30 November. Round 2 introduced
the no-key app, Hindi number parsing, deterministic grading, typed sessions, browser speech,
English mode, optional question handling, phone calls, consented recording and a synthetic evaluation.
The earlier hosted smoke test and 15 phone calls with invented loan terms are historical evidence.
They do not verify the current deployment, all V2 features or outcomes for actual borrowers.

Refer to the [requirements](PRD.md), [system design](HLD.md) and [module contracts](LLD.md) for the
current behaviour and evidence boundaries. The [user stories](USER_STORIES.md) and
[architecture](ARCHITECTURE.md) describe the intended experience and implementation.
Check the [issue log](../bugs.md) before planning a pilot.
