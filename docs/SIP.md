# SIP lab

**Can Leela put in the same ₹12,000, see the same opening and closing price, and still get two different results?**

Yes. In the [SIP lab](https://samjho-production.up.railway.app/invest?lang=en), Leela tries a
systematic investment plan (SIP). She buys ₹1,000 worth of units every month for a year.
The price of one unit is its net asset value (NAV). Both fictional funds start and end at
₹100 a unit. The prices in between determine how many units she buys.

**Dip and Rally are two separate versions of her year.** Each receives the full ₹1,000 every
month. Follow the seventh purchase in each version, then compare all twelve purchases together.

```mermaid
flowchart LR
    dip["Dip · Month 7 at ₹70"] --> du["₹1,000 buys 14.29 units"]
    du -->|After 12 purchases| dv["142.23 units worth ₹14,223"]
    rally["Rally · Month 7 at ₹130"] --> ru["₹1,000 buys 7.69 units"]
    ru -->|After 12 purchases| rv["105.46 units worth ₹10,546"]
    classDef gain fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef loss fill:#ffda94,color:#202317,stroke:#bf792c
    class dv gain
    class rv loss
```

At the same closing price, Dip finishes **₹2,223 above** the contribution and Rally
**₹1,454 below**. The example uses invented prices. It cannot predict a fund's return.

[Try the commands](#a-short-demo) · [Check the arithmetic](#why-the-results-differ) · [Try a fifth loan payment](#what-about-the-loan) · [Inspect the implementation](#boundaries-and-checks)

## A short demo

Use **Try by voice** in English, [Hindi](https://samjho-production.up.railway.app/invest?lang=hi)
or [Malayalam beta](https://samjho-production.up.railway.app/invest?lang=ml), or type one command
at a time. A new microphone session starts a fresh ₹1,000 example. Use fictional figures only.

Wait for **Listening** between turns. Try “Tell me about mutual funds”, “Can you compare
them?” or “अगर बाजार गिर जाए तो क्या होगा?” The lab recognises familiar phrases for the
exercise. If it misses a request, try one short command below. **Resume mic** reconnects
the input during an open session. **End mic** restores the text box.

| Say or type | What to show |
| --- | --- |
| Compare | Both prices finish at ₹100. Dip is worth ₹14,223 and Rally is worth ₹10,546. |
| Market crash | The closing NAV drops to ₹80 after the last purchase. Dip falls to ₹11,378 and Rally to ₹8,436. Both now show a loss. |
| Reset market | Restore the closing NAV to ₹100 and leave the purchases alone. |
| Check budget | Four weekly loan payments leave ₹620. Five put Leela ₹475 short. |
| Quiz me | Answer “yes” to the guarantee question. Samjho explains the risk and asks again. Answer “no”, then “more” when asked about units. |
| Invest 2000 a month | Change the fictional SIP. Ask “Check budget” again. Even four payments now leave a ₹380 shortfall. |
| Stop | End practice. No order or consent record is created. |

For Hindi, try “तुलना करो”, “गिरावट दिखाओ”, “बाज़ार वापस”, “बजट” and “सवाल पूछो”. The quiz answers are “नहीं” and “ज़्यादा”. Say “बंद करो” to stop.

For Malayalam beta, try “താരതമ്യം ചെയ്യൂ”, “വിപണി ഇടിഞ്ഞാൽ”, “ബജറ്റ്” and “ചോദ്യം ചോദിക്കൂ”. Say “ഇല്ല”, then “കൂടുതൽ യൂണിറ്റ്”. “ചോദ്യം ഒഴിവാക്കൂ” exits the quiz. “നിർത്തൂ” ends practice. For a new amount try “മാസം രണ്ടായിരം രൂപ”. Use digits for uncommon amounts. Speech recognition can vary.

## Why the results differ

1. **Buy units.** Divide ₹1,000 by that month's NAV. At ₹100 this buys 10 units.
   At ₹70 it buys 14.2857… units. Select month seven in the chart to compare the two purchases.
2. **Count the units.** Add all twelve purchases before rounding.
3. **Value the holding.** Multiply the accumulated units by the closing NAV. A drop
   **after** purchase twelve changes only this last step. All twelve purchases stay the same.

| Fictional path | Monthly NAVs in rupees | Units held | Value at ₹100 | Value after a 20% drop |
| --- | --- | ---: | ---: | ---: |
| Dip | 100, 95, 90, 85, 80, 75, 70, 75, 80, 85, 90, 100 | 142.2303 | ₹14,223 | ₹11,378 |
| Rally | 100, 105, 110, 115, 120, 125, 130, 125, 120, 115, 110, 100 | 105.4559 | ₹10,546 | ₹8,436 |

**Why might my calculator differ by ₹1?** The [simulator](../app/sip_math.py) keeps exact
fractions. Multiplying Rally's displayed 105.46 units by ₹80 gives ₹8,436.80. The unrounded
holding gives about ₹8,436.47, which rounds to ₹8,436. The table shows four decimal places
for checking. The API and chart round units directly to two decimals and values to the
nearest rupee, with ties rounded up. The result excludes taxes, fees, exit loads, distributions
and timing adjustments.

## What about the loan?

Suppose Leela has ₹6,000 after essentials. Her sample loan requires ₹1,095 weekly. The lab checks how much cash remains after the month's instalments and one SIP.

| Weekly due dates | Calculation | Result |
| --- | --- | --- |
| Four | ₹6,000 − ₹4,380 − ₹1,000 | ₹620 left |
| Five | ₹6,000 − ₹5,475 − ₹1,000 | ₹475 short |

The fifth payment costs another ₹1,095. Changing the market price leaves this gap unchanged
because the example assumes no withdrawals and no cash carried over between months. The
[loan calendar](https://samjho-production.up.railway.app/guide?lang=en#calendar) shows how
five due dates can fall in one month. The lab cannot establish what Leela can afford.
Practice limits are ₹100 to ₹10,000 for a monthly SIP and ₹0 to ₹50,000 after essentials,
in whole rupees.

## Boundaries and checks

- The lab uses invented prices and fixed response rules. It cannot recommend a fund, forecast returns, trade, approve a loan or issue a receipt. Gemini has no role in this exercise.
- Typing needs no provider key. Each `POST /api/invest` supplies the current example and returns an updated plan, calculations and a reply. The [practice code](../app/invest.py) tracks the monthly amount, budget, closing drop and quiz step. The server does not need a stored conversation for the next request.
- Live browser voice uses Sarvam for speech recognition and synthesis. One `/ws/browser?invest=1&lang=en` connection holds the practice state. Hindi uses `lang=hi` and Malayalam beta uses `lang=ml`. There is no phone mode, Samjho replay recording or lender review entry. Never give real account details or codes.
- [Route tests](../tests/test_invest_routes.py) cover input limits, private replies, quiz retries, browser origins, signed browser identity and voice isolation with a stubbed speech worker. [Arithmetic tests](../tests/test_sip_math.py) independently recompute the monthly purchases. These checks do not measure live speech recognition in a noisy room.

For the underlying concepts, [AMFI explains regular investing and rupee cost averaging](https://www.amfiindia.com/investor/become-mf-distributor?zoneName=sip). A regular schedule cannot guarantee a profit. [SEBI explains the Riskometer](https://investor.sebi.gov.in/riskometer.html) used to communicate a scheme's risk level. The two fictional paths have no assigned risk rating.
