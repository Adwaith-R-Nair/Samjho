# Samjho bug register

Updated 13 December 2026. Evidence is synthetic unless the entry explicitly refers to earlier
testing. The [build log](docs/BUILD_LOG.md) records the sequence of changes. The
[test guide](docs/TESTING.md) explains how to reproduce the checks.

## Fixed and covered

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

## Open risks

| Risk | Current response | What would close it |
|---|---|---|
| A correct-looking transcript may misrepresent speech or pressure. | Recheck unclear answers, preserve refusal and keep human review independent. | Consented native-speaker, noise, device and dialect tests with independent labels. |
| Browser and real phone paths may behave differently. | Synthetic 16 kHz runs and offline 8 kHz transport tests. | A consented end-to-end carrier rehearsal on the actual route and device. |
| Records and temporary keys are process-local. | Explicitly label temporary keys and provide local verification. | Durable encrypted storage, role separation, retention policy and controlled key rotation. |
| Speech costs and network failures are external dependencies. | Limit concurrent workers, keep keyless paths and phone quotas. | Enforce provider spend caps, availability alerts and per-user controls at the deployment boundary. |
| Seven dependency deprecation warnings during the current test suite. | Silero still loads and mocked worker tests run. | Validate a compatible upstream Pipecat upgrade. |
