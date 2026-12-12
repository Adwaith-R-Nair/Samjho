# Samjho: roadmap

Status words: **Done** (committed and tested), **Partly done**, **Planned** (not built). The build history with
what broke and how it was fixed is in [BUILD_LOG.md](BUILD_LOG.md). Requirement IDs (FR-n) refer to
[PRD.md](PRD.md). Test suite at the time of writing: 1056 tests, all passing.

## Round 2: 27 to 30 Nov 2026

Submission deadline: Mon 30 Nov, 11:59 pm IST. Each step is one commit after its tests pass.

### Before the build (Fri 27 Nov)

| Item | Status | Notes |
|---|---|---|
| Capture the Round 2 brief and rules | Done | Summary in BUILD_LOG.md |
| Choose what to build: extend Round 1 as "Her voice, not her thumb" | Done | Reasons and honest limits in BUILD_LOG.md |
| Sarvam and Gemini keys created and tested | Done | |
| Twilio paid account (trial accounts cannot call India) | Done (28 Nov) | Account upgraded, Individual compliance profile approved, a US local number bought (Voice only); India enabled in Voice Geo Permissions (BUILD_LOG commit 13) |
| Hosting for the live link | Done (28 Nov) | Railway trial (step 8); a Cloudflare tunnel from the laptop for development and real calls only |

### Build steps

| Step | Work | Status | Evidence in the repo |
|---|---|---|---|
| 1 | App starts with no keys: FastAPI, one-screen UI, `/healthz`, `/api/status`, Dockerfile, docker compose, `.env.example`, CI that boots a fresh clone | Done (BUILD_LOG commit 1) | `app/main.py`, `app/config.py`, `web/`, `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml`, `tests/test_app.py` |
| 2 | Hindi/Hinglish/Devanagari/digit number parser, confusion pairs flagged, fail closed (FR-5) | Done (commit 3) | `app/hi_numbers.py`, `tests/test_hi_numbers.py` (544 cases) |
| 3 | Grader and conversation state machine end to end by typing: catch, repair, recheck, private question, consent, seal (FR-1 to FR-14) | Done (commit 4, six bugs found and fixed; commit 5 adds first-answer vs after-Samjho counts) | `app/flow.py`, `app/grade.py`, `app/lines.py`, `app/loan.py`, `app/numwords.py`, `app/record.py`, `tests/test_flow.py`, `tests/test_source_hygiene.py` |
| 4 | Browser voice: mic over WebSocket, Sarvam speech-to-text and text-to-speech, half duplex, latency per turn (FR-17) | Done (commit 7, latency measured) | `app/voice.py`, `app/browser_serializer.py`, `web/voice.js`, `web/mic-worklet.js`, `tests/test_voice.py`, `scripts/voice_smoke.py` |
| 5 | Gemini help and English mode | Partly done. Gemini answers her questions, fenced to the loan's numbers (commit 9, `app/answer.py`). English mode works by typing and voice. Gemini help with mapping words to facts (FR-18): Planned; grading stays rules-only | `app/answer.py`, `tests/test_flow.py` |
| 6 | Twilio phone channel with call limits and kill switch (FR-19, FR-20); first real call; measure latency | Done. Built in commit 10 and proven in a simulated call; two real calls on 28 Nov (commits 13 and 14): median reply 1.34 s over 22 turns, the second call a full session to the sealed record. Five problems the first call showed were fixed with its exact transcripts. Since then 15 real calls in all (28 to 30 Nov, 4 Indian mobiles, 61 minutes; median reply 1.35 s over 38 turns on 30 Nov). The page that placed a call can end it through Twilio's API (6a83bbc, 41be6a8) | `app/phone.py`, `app/limits.py`, `web/phone.js`, `tests/test_phone.py`, `scripts/call_smoke.py` (live or `--simulate`) |
| 7 | Unaided test sessions with real people on the synthetic loan, recorded only with consent; replay tile (FR-21); field phrases into the eval | Partly done. Consented recording and synced replay are built (commit 12): consent box, spoken recording notice, masked phone numbers, path-checked replay API. Real people on real calls (29 and 30 Nov): two friends, uncoached (friend 1 went from 2 of 5 to 5 of 5 and refused knowing every number; friend 2 said 5 of 5 first time in English), a volunteer on two filmed calls (3 of 5, then 5 of 5 and consent; shown in the demo video with her consent), plus the builder's own calls; every problem they found is fixed with a test from the exact words. No tester's audio is published as a replay, by choice. Planned: more testers, a published consented replay and field phrases into the eval | `app/recording.py`, `web/replay.js`, `replays/README.md`, `tests/test_replay.py` |
| 8 | Railway deploy (hosted live link); smoke test it from another network | Done (28 Nov): https://samjho-production.up.railway.app. Smoke-tested from outside: health, status (no key values), a full typed session to a verifying record, and browser voice audio. Phone calls stay off on the public link | |
| 9 | Eval report, README, deck text, 3-minute video, one-page record summary. Freeze at 18:00 Mon 30 Nov, submit by 21:00 | Partly done: eval harness (commit 6) and a README that only claims what runs, plus `scripts/verify_record.py` (commit 8). README now carries the real-call numbers. Pitch deck drafted on 30 Nov (kept outside the repository). The 2 min 51 s demo video is on YouTube (30 Nov, https://youtu.be/Qfu7QaUBOe0). Round 2 submitted on 30 Nov. Eval report with field phrases and summary page: Planned | `eval/run_eval.py`, `eval/synthetic.jsonl`, `tests/test_eval.py`, `README.md` |

Also done along the way: design docs (commits 2 and 5); a new face, the WebGL thumbprint (commits 18 to 22, 29 Nov);
fixes from the real calls (29 and 30 Nov); and a hardening pass against how people really talk (30 Nov): consent
checks, "are you alone?" before the private question, demands and worries about paying heard anywhere,
a dropped call sealed as incomplete, a gentle prompt after 12 s of silence on the phone, a recap of the three numbers
at the end, and green tolerances tightened to about a rounding (borrower simulator: 69 automatic failures to 13).

### Gates for every step
- No step merges if tests fail or the eval shows any false pass on a critical fact (`tests/test_eval.py`).
- No real personal data in the repository; synthetic loan only; replays only from consenting testers.
- Every README and deck claim points to code or a logged result.

## After Round 2

**Shortlisted for the finale (4 Dec 2026).** Samjho was chosen from entries across India for the in-person
finale on 13 Dec at Scaler's campus in Electronic City, Bengaluru (check-in from 7:30 am, the build closes at
8 pm). Everything below is **Planned**; none of it is built.

### Finale build (13 Dec)
| Item | Why |
|---|---|
| Lender view of records: list, filter by CALLBACK, HOLD_REVIEW and AFFORDABILITY_REVIEW, verify seal | The buyer's screen |
| A queue per case type with deadlines (for example a HOLD_REVIEW answered before disbursal, a CALLBACK within a set time) | Today a case is only written to the record and shown on the panel; nobody is chased |
| SMS recap after the call: the three numbers and the grievance officer's contact, in her language | She keeps what she heard; today the recap is only spoken at the end |
| Load any KFS into the `Loan` shape (`app/loan.py`) from a file or API | Each borrower's own loan instead of the sample |
| One more language through the same engine | Show the engine is not Hindi-only |
| Browser barge-in with echo cancellation | The phone already allows interruptions; the browser is half duplex today |

### Pilot shape
| Item | Plan |
|---|---|
| Partner | One NBFC-MFI branch, shadow mode: Samjho runs alongside the current acknowledgement and does not replace it |
| Measure | Facts right on first answer vs after Samjho (already in every record); correct recall at signing and again later; completion rate; HOLD_REVIEW and CALLBACK volumes; call minutes per loan |
| Safeguards | Borrower consent before any recording, lender data stays in the lender's environment, no decision on the loan is taken by Samjho |
| Reach | Through the two RBI-recognised self-regulatory organisations (Sa-Dhan and MFIN), which can reach member lenders |

### More languages
Kannada, Bengali, Odia and Tamil through the same flow and grader. Each language needs its own number parser,
cue words, spoken lines, fixed answers and tests before it ships; the zero-false-pass gate applies per language.

### Lender integration
| Item | Plan |
|---|---|
| Loan origination system | Trigger a session at disbursal, receive the record back |
| Case routing | CALLBACK to the lender's call team; HOLD_REVIEW to the grievance officer, never to the field officer; AFFORDABILITY_REVIEW to credit review before disbursal |
| Telephony | An Indian telephony provider after KYC, so calls do not arrive labelled "International Call" |
| Storage | Records and audio retained per the lender's policy, with consent; seal verification as a service |
| Pricing | Per completed check, to be validated in the pilot |

The finale projector is available at `/stage` with live channels and nine offline synthetic examples.
