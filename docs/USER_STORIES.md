# Samjho user stories and acceptance checks

Use these fictional conversations to check what the caller hears, what a reviewer can see
and where the prototype stops. The [requirements](PRD.md) define scope and the
[architecture](ARCHITECTURE.md) shows which parts implement it.

[Borrower](#borrower) · [SIP learner](#learner-exploring-a-monthly-investment) · [Operator and reviewer](#operator-and-reviewer) · [Presenter](#presenter) · [Pilot conditions](#conditions-for-a-real-pilot)

## One conversation and three views

Open [sample A in English](https://samjho-production.up.railway.app/stage?lang=en&loan=SAMPLE-JLG-50000)
or [run it locally](../README.md#run-locally). Select **Type instead**. Send one row at a time.
In this fictional scenario the caller has privacy. Use invented replies only.

| Prompt | Type this | What to look for |
|---|---|---|
| Start the explanation? | `Yes` | Permission to begin. The loan decision is still open. |
| Ready to explain it back? | `Next` | The caller can describe several terms in one answer. |
| What did you understand? | `I get 50000 in hand, 1590 deducted, 1094 every week, total 56940` | **4/5**. Cash is wrong. The weekly amount earns credit and stays yellow. Samjho gives the exact ₹1,095. |
| How much reaches you? | `48410` | **5/5**. Only the cash answer changed. |
| Alone? | `Yes` | The private question can now be asked. |
| Did anyone ask for money? | `I do not want this loan. The agent demanded 500 from me.` | The refusal stands. The report needs a separate review. |

```mermaid
flowchart TD
    first["First answer · 4/5"] -->|Correct the cash amount| last["Latest answer · 5/5"]
    last -->|Refuse and report a demand| result["No · Needs a person"]
    result --> caller["Caller · The refusal stands"]
    result --> copy["Receipt · No reason disclosed"]
    result --> staff["Review · Restrict the report"]
    classDef outcome fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef review fill:#ffda94,color:#202317,stroke:#bf792c
    class result outcome
    class staff review
```

**Check the handoff.** If signing is available, choose **Open signed receipt**. The receipt
shows both scores, the exact ₹1,095, the refusal and the need for review. In the same browser,
open [Review](https://samjho-production.up.railway.app/lender) on the same site, find the
new **Live test** and try [R6](#operator-and-reviewer). A typed session appears as a live
test even when its content is fictional.
No one is contacted. See [how scores work](PRD.md#how-to-read-a-score).

## Borrower

| ID | What I need | How to check it |
|---|---|---|
| B1 | I want to know why the amount I receive is smaller than the offer. | On [the guide](https://samjho-production.up.railway.app/guide?lang=en), choose sample A and ask about the fee. The spoken and written explanation should subtract ₹1,000 and ₹590 from ₹50,000 to get ₹48,410. Slower playback must work without a microphone. [Audio checks](../tests/test_spoken.py) |
| B2 | I need to compare what I can pay in a bad week without giving anyone my income. | Move the example slider to ₹800. Sample A is ₹295 short and B has ₹115 left. Only the browser computes these amounts. Ask about a missed payment. The guide should say the late charge is unspecified. It must never choose a loan. [Guide checks](../tests/test_guide.py) |
| B3 | I may have an ordinary mobile and prefer to talk. | With permission, a demo operator can request a phone call. Nobody needs to install an app on the receiving phone. With calls off or an invalid number, no call starts. Automated tests use a fake dialler. [Phone checks](../tests/test_phone.py) |
| B4 | I want to explain the numbers in my language. | Speak or type Hindi, English or the Malayalam beta for either example. An incorrect payout earns a targeted explanation. Both first and corrected results stay visible. A typed custom statement cannot start Malayalam. [Language checks](../tests/test_v2_channels.py) |
| B5 | I want to hear the numbers again without agreeing. | At the decision say “recap”, “हिसाब सुनाओ” or “ചുരുക്കം”. The current figures play again. The five grades remain unchanged, the decision stays open and a fresh refusal is respected. [Read-back checks](../tests/test_guide.py) |
| B6 | I want to decline even if I answered everything correctly. | Open the Malayalam example and choose See outcome. It ends with 4/5 first, 5/5 after correction and No. The receipt must keep both the final score and refusal. [Session checks](../tests/test_malayalam.py) |
| B7 | I may be under pressure, just listening or asking for time. | Try a coached answer, followed by agreement. The concern remains open. A no still stands. In a fresh session a personal, unconditional agreement works. Do not claim to detect who spoke. [Choice checks](../tests/test_choice_v2.py) |
| B8 | I want to answer a sensitive question only when alone. | Say someone came in. There should be no repetition of the private question and no signed agreement. An explicit refusal still stands. No complaint is transmitted. [Private turn checks](../tests/test_private_safety.py) |
| B9 | I want a copy of the figures and choice that leaves out my words. | The operator can save a signed receipt in the browser. It omits speech, phone number and report details. Changing the decision or review status invalidates the signature. Independent delivery to a phone remains future work. [Receipt checks](../tests/test_receipts.py) |
| B10 | I want to find the month when an extra instalment comes due. | Open Payment calendar, move the first date and jump to a later month. The first uncovered day should match the running total for that month. [Date checks](../tests/calendar.test.cjs) |
| B11 | I want to refuse and report an extra demand in the same breath. | At the English private question say “I do not want this loan. The agent demanded 500 from me.” Verify both the refusal and a separate hold. The signed summary shows that review is needed and omits the reason. [Private amount checks](../tests/test_private_demand_amount.py) |

## Learner exploring a monthly investment

- I can ask in English, Hindi or Malayalam beta why the same ₹12,000 invested over a year has two different
  outcomes. I can inspect month seven by keyboard or touch, then try a drop after purchase twelve.
- I can ask what happens in a month with a fifth loan payment. With ₹6,000 after essentials
  and ₹1,000 set aside, I see ₹620 left turn into a ₹475 gap.
- If I assume profit is guaranteed, I can hear why that fails and retry. I can leave without
  a transaction or loan decision. [Example and checks](SIP.md)

## Operator and reviewer

| ID | What I need | How to check it |
|---|---|---|
| O1 | I need to catch incorrect arithmetic before speaking. | The incorrect typed example leaves ₹500 unexplained. **Check figures** refuses the statement and issues no token for it. Change cash received from ₹28,500 to ₹29,000, check again and use the new terms. [Statement checks](../tests/test_loans.py) |
| O2 | I need a safe way to rehearse a difficult last turn. | In [the reply lab](https://samjho-production.up.railway.app/lab?lang=en), change the last reply while holding all five grades constant. The reference and trial must each execute the engine. A trial permits at most one follow-up and produces no review row. [Lab checks](../tests/test_challenge.py) |
| O3 | I need a live call to fail visibly if the voice service drops. | A transient audio error discards a possibly clipped answer and asks again. A failed connection must not turn silence into a yes. A simulated call requests hangup once. [Failure checks](../tests/test_voice_failure.py) |
| O4 | I want to know how many people needed help on a phone. | Before starting, enable Device rehearsal. Keep failed starts and mark each attempt before opening a new session. Report records received separately. An unaided refusal can complete the task. [Handset rehearsal](PILOT.md#handset-rehearsal) |
| R1 | I need to find unanswered questions without exposing the conversation. | The review screen separates understanding, decision, and action. Check a record and print its summary. A different browser without privileged access must not see it. [Queue checks](../tests/test_lender.py) |
| R2 | I want to improve the explanation without optimising for sales. | Open What to explain again. Separate live tests from synthetic examples. For each fact, show how many were checked, missed, corrected and still unresolved. Missing checks stay separate. [Insights checks](../tests/test_insights.py) |
| R3 | I want to compare two explanations of the same number. | Play A and B for a preview. For a fresh listener play one random version, then mark the unaided response. Changing language separates the counts. [Pilot method](PILOT.md) |
| R4 | I need to estimate review effort. | In **Estimate cost**, load the fictional example. Reducing completions from 80 to 40 with costs unchanged should increase the cost per completion from ₹9 to ₹18. [Cost calculation](PILOT.md#what-it-costs) |
| R5 | I need to check a different weekly quote. | On a verified receipt choose **Try ₹5 more**. A projects ₹260 more over 52 weeks. B projects ₹250 more over 50. Editing the receipt copy hides the comparison. Restoring it clears the input and preserves the signed choice. [Comparison checks](../tests/receipt-comparison.test.cjs) |
| R6 | I need to respect a refusal while protecting the report. | For B11 open **Test a staff decision**. **Call again now** and **Close on refusal** both fail. **Restrict the report** matches the suggested step. The exercise sends nothing and leaves the case intact. [Staff checks](../tests/test_handoff.py) |
| R7 | I want to know what survived a restart. | Run the [recovery drill](RECOVERY.md). With the full seal and separate key, confirm the refusal and protected instruction. The ordinary review queue and full transcript remain unavailable after restart. |

## Presenter

- I can scroll through the story without starting sound, switch among three languages and press
  play for narration. During a conversation I can see the fingerprint change as a fact is checked.
  A person who cannot distinguish the colours can read the labels and symbols. Private choices
  return to violet. Check that a credited ₹1,094 displays **≈ Almost** while ₹1,095
  displays **✓ Right** on sample A.
- I can present a single turn to a room. Start a walkthrough, choose **Focus view** and pause.
  Check that the five marks match the detailed view after Escape.
- I can demonstrate the difference between remembering terms and agreeing. Play **Two endings**
  and compare the same agreement with an extra payment demand. The replay should go to private
  review even with five facts correct. Change a copy of its signed receipt and restore it.
  The signed original must still verify. [Story tests](../tests/test_story.py)

## Conditions for a real pilot

A lender would need a safe, authorised call route, borrower identity and privacy procedures,
an alternative for people who cannot speak privately, independent language review and a staffed
path for questions and disputes. Validate later recall independently. A correct answer on a call
alone cannot establish long-term understanding. See [roadmap](ROADMAP.md).
