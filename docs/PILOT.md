# Can a clearer explanation help someone remember a fee?

Samjho is a prototype for a lender's training and operations teams. This is a proposed test
with invented terms. No lender has agreed to run it. The current app measures answers during
the conversation. It cannot establish understanding tomorrow, freedom from pressure, identity
or whether someone should receive a loan.

## Handset rehearsal

Try the current build on the operator's own phone before inviting another listener. This checks
the device and the conversation. A separate experiment below tests the wording.

1. **Prepare.** Follow the [phone setup](../README.md) and [rehearsal checks](TESTING.md).
   Use a private space, a verified destination, fictional terms and recording off. Calls can cost
   money. On Stage select English and sample A. Open **Device rehearsal** and enable
   **Count attempts in this tab** before placing the call. Leave the projector off.
2. **Check the sound and the correction.** Listen through the handset. Give ₹50,000 as cash
   received and get the other four facts right. Listen for the correction, then give ₹48,410.
   Check whether speech was clipped and whether first and final scores reflect the change.
3. **Check the ending.** In this fictional scenario the caller is alone. At the private question
   say “I do not want this loan. The agent demanded 500 from me.” Check that the phone hangs up,
   the refusal stands and review remains open. On the verified receipt, try ₹5 more. The ₹260
   projection should leave both outcomes intact. Report missing audio or a missing record.
4. **Mark before restarting.** Choose **Unaided**, **Assisted**, **Failed** or **Unknown** before
   **New session**. Keep failed starts and retries. A dropped call may still return a record.
   Mark a scripted operator run separately from any new listener's unaided experience. Clear
   the tab tally between groups after noting aggregate counts.

For a willing new listener, use a fresh sample and hide the screen. Ask them to explain what
they would receive and repay, then choose freely. Give no target amounts or preferred decision.
Note the first place they needed help. Keep names, phone numbers, speech and recordings out of
the notes. A volunteer role-play cannot establish outcomes for borrowers.

| Report separately for each channel, language and group | What to record |
|---|---|
| Reach | Attempts, failed starts, records received and calls that visibly ended on the handset |
| Independence | Unaided, assisted, failed and unknown outcomes, including refusals |
| Reliability | Missed or clipped turns, incorrect choices, lost concerns and the first failure step |

The tab counts attempts, marks, records and the slowest service reply. Check handset behaviour
manually. If the call route is unavailable, label any browser microphone run separately.

## One question for a branch

Which figure do people most often misunderstand, and what happens when a person cannot
explain it or reports pressure? Map the current explanation, the person responsible for
reviewing each exception, the time spent and the available alternative for a shared phone.
Ask which existing step a voice check could improve. Keep the lender's normal process in
place during any comparison.

| Role | In a rehearsal | Before a field trial |
|---|---|---|
| Branch trainer | Select a missed fact and listen to the two scripts. | Check terminology, language and accessibility with intended users. |
| Operations lead | Count attempts, completions and staff minutes. | Agree on eligible products, a baseline, costs and staffing. |
| Independent grievance reviewer | Check a fictional hold and a separate refusal. | Establish confidential access, a safe response channel and escalation ownership. |
| Facilitator | Ask a fresh listener for the number they heard. | Obtain permission for any follow-up and use an independent assessor. |

## Run a short practice round

1. Open [Review](http://localhost:7860/lender). Expand **What to explain again**. Keep
   synthetic and live tests separate. Compare first misses with the number actually asked.
   A person who did not reach a question supplies no grade for it.
2. Follow the suggested fact into **Test an explanation**. This always uses sample A,
   independent of the selected case. The five comparisons each have an English and a Hindi
   version. A and B here mean two explanations of the same fictional terms.
3. Preview both versions privately. For example, one explanation of deductions adds ₹1,000
   and ₹590. The other gives ₹1,590 first and then breaks it down.
4. For each willing new listener, turn the screen away and play **one** random version.
   Ask the displayed question without hints. Mark recalled, missed or no response. For this
   exercise use the exact amount or the weekly frequency. These human marks are independent
   of the application's automated grading tolerances.
5. Discard a failed playback. Do not discard a wrong answer. The denominator includes
   missing replies. The per-version counts stay in memory in that tab and clear on reload.
   No outcome, name or recording is sent to the server. Switching language or fact shows
   the corresponding separate counts.

An immediate recall check can catch confusing wording. A few practice rounds cannot show
that a script is better. The app does not test statistical significance or automatically
change a real disclosure.

## What would count as evidence

For an approved pilot, compare the existing explanation with one revised explanation of
the same terms. Use independent participants and random assignment within language and
product. Predefine the primary question and needed sample size with the partner. Ask about
cash received and deductions the next day without reading the terms again. Record the
fraction correct among everyone assigned to each version, follow-up coverage, the fraction
correct among respondents and missing counts separately. Keep people who declined in scope
only if they separately agreed to follow-up.

Monitor wrong acceptances, lost refusals, disclosures on shared phones, unresolved questions,
unnecessary holds, repeated prompts, call abandonment and staff time. Stop the trial if a
private answer leaks or an unsafe agreement clears. Investigate and retest before resuming.
The prototype cannot provide staff access controls, identity assurance, durable follow-up or
grievance delivery for such a trial.

## What it costs

Use **Estimate cost** for one batch, with costs from all attempts. Enter the started and
completed checks, carrier and speech costs, other costs, staff minutes and hourly staff cost.
Include retries once and count completed refusals. A lost call still costs money.

```text
staff cost = total staff minutes × hourly staff cost / 60
batch cost = carrier and speech costs + staff cost + other costs
cost per completed check = batch cost / completed checks
```

The optional example is fictional. With 100 starts, 80 completions, ₹400 in service costs,
₹20 in other costs and 60 staff minutes at ₹300 per hour, the batch costs ₹720. That gives
₹9 per completion. With the same costs and only 40 completions, it becomes ₹18. Zero
completions leaves the cost per completion undefined.

For a buying decision compare the same eligible batch against the branch's current staff
time and costs, including rework. Confirm safe reachability and participation before
estimating volume. A possible pricing unit is a completed check regardless of the person's
decision. There are no measured savings, customer prices or revenue projections here.
