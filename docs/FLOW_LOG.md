# Built by voice: Wispr Flow log

During Round 2, Adwaith dictated build instructions with Wispr Flow on Windows in a mix of
English, Hindi and Malayalam. This historical log records the original build sessions.
The finale changes and their verification are tracked separately in the [build log](BUILD_LOG.md).

**Reading this log today** · Follow three changes from the original build to the current product.

| Original observation | Where to see the current behaviour |
|---|---|
| An unfamiliar question needed a useful reply. | [When the app uses a language model](EXPLAINED.md#1-where-does-ai-help) |
| A caller could refuse in the middle of a question. | [Follow a refusal and a payment report](ARCHITECTURE.md#a-refusal-with-a-report) |
| A thumbprint could show which facts needed attention. | [Read the five rings](../README.md#read-the-fingerprint) |

## Round 2 sessions

| Date (IST) | Dictated (summary) | Result in the repo |
|---|---|---|
| 27 Nov | Read the Round 2 brief and rules on the dashboard; compare extending Round 1 against new ideas with ChatGPT, Gemini and Claude; pick the strongest | Decision: extend Samjho as "her voice, not her thumb" |
| 27 to 28 Nov | Set up Twilio, Sarvam, Gemini and hosting; start the build phase by phase in the Praman commit style | First commit: app starts with no keys, CI boots it from a fresh clone |
| 28 Nov | Tested "Talk in the browser" with his own voice and dictated what went wrong: every question got "the lender will answer" | Three-layer question answering (fixed answers, fenced Gemini, move on after three questions, raised to five on 30 Nov) |
| 28 Nov, evening | Was guided step by step through the Twilio setup (upgrade, compliance profile, a US number, India in Voice Geo Permissions, a Cloudflare tunnel); took two real calls on his own mobile playing a borrower in Hindi, then dictated what went wrong on each | Two real calls, the second a full session to the sealed record (median reply 1.34 s over 22 turns); fixes for split amounts, the answer to the question asked, a callback announced twice, a stale latency reading, the 5-minute limit, a cued answer losing to a guess, and a missing fixed answer |
| 29 Nov | Asked for a new face that is "unique and immersive, not a typical AI website"; chose between five designs by voice ("go with D plus E's number effect"); set up the Railway live link by being talked through it | The WebGL thumbprint front end, live at samjho-production.up.railway.app |
| 29 to 30 Nov | Called two friends from the page, then dictated what each call got wrong, often mid-call ("he said the call just got cut", "Samjho asks question after question"); decided by voice not to coach testers and not to publish a tester's audio | Twelve fixes from real calls, each with a test from the exact transcript: the first-call silence, "I do not agree" sealed as consent, "kijiye na" read as no, questions mid-check, numbers in English, asking for a person |
| 30 Nov, morning | Self-test calls in English and Hindi; then "take your time... talk things out with GPT, Gemini" | Four parallel reviews (171-case borrower simulator, code audit, field review, ChatGPT and Gemini); consent that fails closed, "are you alone?", bribes and affordability heard anywhere; simulator failures 69 to 13 |
| 30 Nov, midday | "We can tighten it"; "make the deck in such a way that we'll be getting the first position" | Tighter grading bands; the pitch deck, reviewed by a judge agent, ChatGPT and Gemini |

In all, 156 spoken instructions (about 9,500 words) from the first idea on 19 Nov to submission day, counted from the session log. None were typed.

On 12 Dec the finale build added configurable call limits for phones sharing the booth network.

On 13 Dec the live stage and review queue added nine labelled synthetic examples, a record edit exercise,
separate scores and decisions, and a printable summary. These changes do not add to the Round 2 dictation count.

The same build added a second synthetic loan and a statement check that shows a missing Rs 500 before a call.

The current [opening story](https://samjho-production.up.railway.app/) uses illustrated chapters.
The earlier interface remains at [Classic](https://samjho-production.up.railway.app/classic).
The original instruction count applies only to the November build.
