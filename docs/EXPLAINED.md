# Leela’s loan in five questions

[Try the conversation](../README.md#try-that-exact-conversation) · [See the system](ARCHITECTURE.md) · [Check the evidence](TESTING.md)

Leela is a tailor. A school has ordered uniforms and she needs another sewing machine.
The lender offers **₹50,000**. If the machine costs ₹50,000, can she pay for it from the loan alone?

She receives ₹50,000 less a ₹1,000 fee and ₹590 insurance. That leaves **₹48,410**, so she
is **₹1,590 short**. Samjho asks her to explain the terms in her own words. This is called
**teach-back**. She can ask a question, correct a mistake or stop.

## 1. Where does AI help?

Suppose Leela asks, “Why is the amount in my account smaller?” Two different tasks are involved.
A speech service turns her voice into words. The app then needs to work out what she is asking.
A typed question skips the speech step.

```mermaid
flowchart TD
    Q["Leela asks a question"] --> K{"Do the built-in rules recognise it?"}
    K -->|Yes| R["Use the matching explanation"]
    K -->|No| M{"Can optional Gemini pick a supported topic?"}
    M -->|Valid topic| R
    M -->|Unavailable or unsure| U["Fall back to a fixed reply or a person"]
    R --> A["Fill in figures from this loan"]
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef choice fill:#ffda94,color:#202317,stroke:#bf792c
    class R,A core
    class U choice
```

For an eligible unfamiliar Hindi or English question, Gemini can return a **topic** such as
repayment. It receives the question and instructions. The question can include details Leela
volunteers. The app keeps the loan statement and supplies the wording and figures. A wrong
topic can still lead to an irrelevant explanation. Malayalam beta uses its own rules.

**The safeguard.** A reply that invents a number or adds an unexpected field fails the topic
check. The model cannot change the loan, give points or record her decision.
[Follow a phone turn](ARCHITECTURE.md#what-happens-during-one-phone-turn) · [See the answer rules](../app/answer.py)

### What does “extra” mean?

Ask `What is the reason for the additional ₹6,490?` The number is deliberately wrong.
The answer depends on where you start.

| Compare the ₹56,940 repayment with | Difference | Meaning |
|---|---:|---|
| ₹50,000 offered | ₹6,940 | Already included in the 52 weekly instalments. |
| ₹48,410 received | ₹8,530 | Includes the ₹1,590 taken out before payment. |

Interest is the price of using borrowed money over time. A loan’s annual percentage rate
(APR) describes yearly borrowing cost. [See the distinction between interest and APR](https://www.consumerfinance.gov/ask-cfpb/what-is-the-difference-between-a-loan-interest-rate-and-the-apr-en-733/).
The fictional statement gives an APR of 32.8% but no separate interest schedule.
The app can show both differences and cannot attribute every rupee to interest.

## 2. Why can a yellow answer earn a point?

Leela says **₹1,094** a week. The statement says **₹1,095**. A one-rupee gap is about
0.09% of the instalment. The prototype allows 1% for recall. It says “Almost correct” and
reads out ₹1,095. The signed figure stays exact.

| If Leela says | What she sees | Recall credit |
|---|---|---|
| ₹1,095 | Green ✓ · Exact | Yes |
| ₹1,094 | Yellow ≈ · Almost | Yes |
| ₹1,052 | Yellow ? · Check again | No |
| ₹500 | Red ≠ · Mismatch | No |

These examples assume a clear answer to the weekly payment question. “Is it ₹1,095?”
is a question. A number alone cannot tell the app what the caller meant.

**Deterministic** means that the same statement, conversation state and recognised words
run through the same grading rules. Two recordings can produce different words. Those
speech errors are a separate problem.
[Read each ring](../README.md#read-the-fingerprint) · [See the thresholds](LLD.md#3-number-parsing-assignment-and-grading)

## 3. Can the same rules handle a different loan?

Yes. The numbers come from a **Key Facts Statement (KFS)**, a summary of the loan terms.
To try it, open [Conversation](https://samjho-production.up.railway.app/stage?lang=en),
choose **Check a KFS** and enter this fictional example where access is enabled.

| Field | Value |
|---|---|
| Lender and reference | Demo lender · KFS-LAKH |
| Offered, processing fee, insurance | ₹1,00,000 · ₹2,000 · ₹1,200 |
| Net paid to Leela | ₹96,800 |
| Weekly payment and number of weeks | ₹2,220 × 50 |
| Total repaid | ₹1,11,000 |
| Annual percentage rate (APR) | 32% supplied for this example |

Choose **Check figures**. Try ₹2,219 at the instalment question. The correction is now
**₹2,220**. Change the total to ₹1,10,999 and check the statement again. The arithmetic
fails because 50 payments add up to ₹1,11,000.

The checker accepts a limited range of weekly examples with 48 to 56 payments. It also
rejects figures that are too easy to confuse. It cannot verify the document’s origin or
recalculate APR. Use typing in Hindi or English for custom samples. Operator phone calls
require separate setup. Browser mic and Malayalam use the built-in examples.
[See the input checks](LLD.md#2-statement-selection-and-eligibility)

## 4. What happens if she gets 5/5 and says no?

Leela confirms she can speak privately, refuses and reports an extra payment demand.
The same conversation leaves three separate results.

| Question | Result | Consequence |
|---|---|---|
| Could she explain the five facts? | 5/5 | Keep the first answers and corrections. |
| What did she choose? | No | Close the conversation with her refusal. |
| Is there a concern? | Yes | Keep a private review open. |

A high score never approves a loan. A review flag never authorises a phone call.
If privacy is unclear, Samjho skips the sensitive question. The prototype cannot know
who else is in the room. [Try the six replies](USER_STORIES.md#one-conversation-and-three-views)
or [trace the refusal](ARCHITECTURE.md#a-refusal-with-a-report).

## 5. What can a reviewer actually prove?

**Try an edit.** On the finished conversation choose **Verify original** and **Edit one word**.
Each event is linked to the previous one by a digital fingerprint called a hash. An edit
breaks that link. Someone able to replace the entire record could rebuild the links.

**Check the signed copy.** Open the signed receipt when available. Its digital signature
lets someone with the trusted issuer’s public key check that the signed summary is intact.
The receipt leaves out her words and the reason for review. It cannot establish who
spoke, whether she felt safe or whether a staff member followed up.

**Try a later quote.** Choose **Try ₹5 more**. An extra ₹5 each week over 52 payments
would cost ₹260. This comparison runs in the browser. It never changes the agreement or
proves that any money was collected.

[See what leaves the browser](SECURITY.md#what-leaves-the-browser-during-verification) · [Practise recovery](RECOVERY.md) · [Run the tests](TESTING.md)

## Explore further

- **Can she afford five payments in March?** [Try the payment calendar](../README.md#the-fifth-monday).
- **Can two funds finish at the same price with different results?** [Follow one monthly purchase](SIP.md).
- **Does this improve real outcomes?** [Read the proposed pilot](PILOT.md). The examples above are simulations.
- **How would I build it?** Start with [the system map](HLD.md), then read [the detailed design](LLD.md).
