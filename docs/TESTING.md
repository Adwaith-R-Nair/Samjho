# Testing and rehearsal

Use synthetic loan details and made-up replies only. The ordinary test suite and evaluation need
no external service. Test code isolates local credentials. Run commands from the repository root
in a Python 3.11 environment with `requirements-dev.txt` installed.

## Repeat the checks

```sh
python -m pytest -q
python -m eval.run_eval
python scripts/build_guide_audio.py
python -m pip check
```

The separate evaluation checks 71 labelled fact expectations on 53 synthetic phrases for
the first loan. It does not measure Malayalam, live transcription, consent safety or outcomes
for borrowers. A new failure case should have a minimal synthetic regression test with a
specified decision, grade or observable event. Do not put recordings or raw transcripts in tests.

Optional tools used for the release review include Ruff, Pyright, pip-audit, pytest-cov,
Playwright and axe-core. They are development tools and are unnecessary for running the app.
For a coverage run install pytest-cov separately and use
`python -m pytest -q --cov=app --cov-report=term-missing`.

Run `node --test tests/receipt-comparison.test.cjs` to check whole-rupee amounts, both sample terms,
a legacy receipt and removal of the comparison after an edit or a failed check.

## Off-script review

```sh
python -m pytest -q tests/test_frequency_safety.py tests/test_amount_safety.py tests/test_private_safety.py tests/test_private_demand_amount.py tests/test_demo_promises.py tests/test_judge_scenarios.py
```

The review started from the release at `67d778a`. A targeted 57-case development suite passed
42 before fixes. A fresh reviewer then froze 35 different turns before trying the revised build.
It passed 28 initially. Two clear agreements and one deferral needed clarification, one demand
was missed, a denial triggered a false hold, privacy was lost on a repeat, and a conflicting term
was overlooked. The last criterion checked an explicit duration conflict as well as frequency.
After revisions both sets passed on three runs. Repeating deterministic tests does not provide
independent samples. Treat exposed cases as regression checks. The public tests above cover the
failure modes and controls. Neither set estimates a population error rate.

## Local demonstration without keys

Start `python -m uvicorn app.main:app --host 127.0.0.1 --port 7860` with no keys, calls off and
recording off. Use localhost or the loopback address for WebCrypto. Only one server worker is supported.

| Step | Expected |
|---|---|
| Open [Guide](http://127.0.0.1:7860/guide). Play the first explanation at slow speed. Switch to sample B and Malayalam. | The text and audio change together. All 48 guide clips can play without a speech account. The microphone button reflects service availability. |
| Compare ₹800 in one week. Ask about a missed payment. | A is ₹295 short. B has ₹115 left. No late charge is invented. |
| Open [Stage](http://127.0.0.1:7860/stage) and check the incorrect statement. | Report a ₹500 discrepancy. No usable token returned. Correct and accept, then confirm the stage uses the new figures. |
| Use [the Malayalam example](http://127.0.0.1:7860/stage?lang=ml), pause, advance, then see the outcome. | A payout of ₹50,000 fails. ₹48,410 corrects it. The right count moves from four to five. The borrower declines. |
| Verify the record, edit one word, then verify the original again. | Original valid, edited copy rejected, original still valid. |
| Open the receipt. Save a copy and the issuer public key separately. Change the decision or review status, restore it, and print. Legacy files show review status unavailable. | The ticket is hidden for the edited copy. Restoring shows a verified one-page summary. The downloaded receipt omits raw words. |
| Use [Try a reply](http://127.0.0.1:7860/lab) with an English coached answer, then say yes. Try again and say no. | Review is required even after a yes. A no stands. Both sides retain 5/5. A new trial starts from the original sample. |
| End a typed session early and open [Review](http://127.0.0.1:7860/lender). | A separate live-test row shows incomplete and a callback. The lender summary and insights contain no transcript. |

For a manual Malayalam role-play choose the first sample and type the following replies, one per
turn. Use only for rehearsal. The walkthrough uses native number words as well.

```text
അതെ
അടുത്തത്
50000
48410
1590
1095
ആഴ്ചതോറും
56940
ഞാൻ തനിച്ചാണ്
ആരും ചോദിച്ചിട്ടില്ല
ചുരുക്കം
എനിക്ക് വായ്പ വേണ്ട
```

## Negative checks

- With no issuer key available for verification, do not present any verified figures. Retry
  when available. A restart with a different temporary key cannot validate the earlier receipt.
- Open a saved file at [Receipt check](http://127.0.0.1:7860/proof). A malformed or modified
  document should hide the ticket. With a separately obtained key, the optional record comparison is
  `python scripts/verify_receipt.py receipt.json --key public.txt --record record.json`.
- Reject mic permission or cancel during permission. No active audio track should remain. Switch to
  typed input. A provider failure must not accept a partial reply.
- Check keyboard focus, reduced motion, light and dark themes, mobile sizing, request errors and
  retry. The V2 review used Chromium at 390×844, 1366×768 and 1440×900. Automated checks are not
  equivalent to testing with people who have accessibility needs.

## Repeat the browser checks

With Node 22 and Google Chrome installed, run these from the project root in the Python environment.

```sh
npm install --prefix scratch/browser --ignore-scripts --no-save playwright-core@1.66.0 axe-core@4.14.1
python -m scripts.browser_smoke
```

The runner binds an unused loopback port, starts a single local worker with provider keys and
calls disabled and closes it on exit. It tests three viewport sizes, focus visibility, overflow,
selected axe-core rules, the payment calendar, Focus view, the Malayalam correction, altered and restored receipts, repeated
coaching, slower playback, loan selection, review counts and cancellation of a pending mic request.
It uses a simulated microphone permission response. It cannot measure real audio quality.
The manual checklist also covers network failures and the carrier route.

## Live synthetic speech

These optional commands consume Sarvam credits. They generate only script inputs, start a local
server with telephone calls and recording disabled, and stream generated samples over the browser
audio WebSocket. They do not call a telephone, test a physical microphone or require a person.

```sh
python -m scripts.pilot_smoke malayalam --live
python -m scripts.pilot_smoke guide --live
python -m scripts.pilot_smoke lab --live
```

A successful Malayalam run requires a clean close, returned audio, a correction from 4/5 to 5/5,
a refusal and a verified receipt matching the sealed record. The English guide expects compare,
missed payment and stop. The English lab expects a recheck and then refusal. The checks report timing from socket startup to first audio, the slowest reply after input audio, turn counts, state path, grades, closure and receipt checks when available. They omit transcripts. Use `node --test tests/browser_voice.test.cjs` for six offline mic lifecycle checks. Report failed runs
alongside passes. Synthetic voices do not establish pronunciation quality or human comprehension.

## Real phone rehearsal

The operator must arrange permission, verify the intended destination, switch recording off,
check the public route and place the call personally. Use only a fictional loan. Test a correction,
a question, a refusal, and a dropped call. Confirm on the handset that the call actually ends.
A local mock can verify that a hang-up was requested but cannot verify carrier behaviour.

## Review rehearsal

Use [the pilot steps](PILOT.md) with fictional terms. The browser check covers clip playback,
a missing reply, changing language, clearing counts, cancellation and invalid completion totals.
All inputs are synthetic. A passing check cannot establish whether a new explanation helps.

## Apply the weekly payment

On the English guide, choose A and **Test me**. Select **I have enough**, then **I fall short**.
Look for ₹120 left after four payments and ₹975 short after five. In B the order changes.
Try a wrong guess and **Show me**. Check the arithmetic, then switch topics or stop.
There should be no review case. Use `python scripts/pilot_smoke.py month --live` only for
a paid speech check with synthetic replies. This does not test a handset.

## Device rehearsal

Use willing participants with fictional examples and recording off. Enable the Stage tally
before opening the microphone or submitting a test call. The phone route requires a separate
operator setup. Mark the latest attempt before selecting **New session**. An unaided refusal
can complete the task. A dropped call can still deliver a record. Keep failures in the count.
The slowest reported value measures the voice service. Measure what a listener hears separately.
Clear the tally before lending the laptop to someone else. These are facilitator observations.

Run `node --test tests/browser_voice.test.cjs tests/rehearsal.test.cjs tests/calendar.test.cjs` for microphone,
counter and weekly date tests. The optional browser walkthrough simulates permission denial and checks that
a failed attempt survives a reload and clears on request. Offline phone tests use generated
8 kHz frames, simulated services and a mock socket. They do not test a real carrier.

## Illustrated story

The browser runner also checks keyboard entry, slower playback, seeking, pause and reduced motion, both payment predictions,
language changes and the two signed endings. It simulates a lost request, missing audio and a delayed
response after switching chapters. The original Stage receipt must survive a story verification.
The runner recomputes SHA-256 independently and compares the exact count of changed bits.

To try this manually, open the root page. Skip to Two endings. Compare the two agreement lines,
then select Refusal and More time. Open the second receipt and change its review status on a copy.
Restore it and return to Conversation. Only the latter can start a new live test from the story.
