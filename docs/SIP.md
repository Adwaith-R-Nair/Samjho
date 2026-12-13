# SIP lab

Open **SIP lab** at `/invest`. Ask the judge, “If two funds both start and finish at ₹100 a unit, will Leela have the same amount in both?”

Leela tries a systematic investment plan (SIP) of ₹1,000 each month. A SIP means investing regularly. Net asset value (NAV) is the value of one mutual fund unit. In each example she makes twelve purchases, putting in ₹12,000 in total. **Dip and Rally are two separate versions of her year.** She never divides the money between them.

## A short demo

Use **Try by voice** in English, Hindi or Malayalam beta, or type the commands below. A new microphone session starts a fresh ₹1,000 example. Use fictional figures only.

| Say or type | What to show |
| --- | --- |
| Compare | Both prices finish at ₹100. Dip is worth ₹14,223 and Rally is worth ₹10,546. |
| Market crash | Drop the final NAV to ₹80. Both examples now show a loss. |
| Reset market | Restore the closing NAV to ₹100 and leave the purchases alone. |
| Check budget | Four weekly loan payments leave ₹620. Five put Leela ₹475 short. |
| Quiz me | Answer “yes” to the guarantee question. Samjho explains the risk and asks again. Answer “no”, then “more” when asked about units. |
| Invest 2000 a month | Change the fictional SIP. Ask “Check budget” again. Even four payments now leave a ₹380 shortfall. |
| Stop | End practice. No order or consent record is created. |

For Hindi, try “तुलना करो”, “गिरावट दिखाओ”, “बाज़ार वापस”, “बजट” and “सवाल पूछो”. The quiz answers are “नहीं” and “ज़्यादा”. Say “बंद करो” to stop.

For Malayalam beta, try “താരതമ്യം ചെയ്യൂ”, “വിപണി ഇടിഞ്ഞാൽ”, “ബജറ്റ്” and “ചോദ്യം ചോദിക്കൂ”. Say “ഇല്ല”, then “കൂടുതൽ യൂണിറ്റ്”. “ചോദ്യം ഒഴിവാക്കൂ” exits the quiz. “നിർത്തൂ” ends practice. For a new amount try “മാസം രണ്ടായിരം രൂപ”. Use digits for uncommon amounts. Speech recognition can vary.

## Why the results differ

Divide each contribution by that month's NAV to get the units purchased. At ₹100, ₹1,000 buys 10 units. In month seven, ₹1,000 buys about 14.29 units in Dip at ₹70 and 7.69 in Rally at ₹130. The lower prices let Leela accumulate more units in Dip before its recovery.

| Fictional path | Monthly NAVs in rupees | Units held | Value at ₹100 | Value after a 20% drop |
| --- | --- | ---: | ---: | ---: |
| Dip | 100, 95, 90, 85, 80, 75, 70, 75, 80, 85, 90, 100 | 142.2303 | ₹14,223 | ₹11,378 |
| Rally | 100, 105, 110, 115, 120, 125, 130, 125, 120, 115, 110, 100 | 105.4559 | ₹10,546 | ₹8,436 |

The simulator adds exact fractions of units and multiplies the total by the closing NAV. The table above shows four decimal places for checking. The API and chart round units directly to two decimals and values to the nearest rupee, with ties rounded up. The optional drop occurs **after** purchase twelve, so all twelve purchases stay the same. The result is the value of the units at that instant. It excludes taxes, fees, exit loads, distributions and timing adjustments.

## What about the loan?

Suppose Leela has ₹6,000 after essentials. Her sample loan requires ₹1,095 weekly. The lab checks how much cash remains after the month's instalments and one SIP.

| Weekly due dates | Calculation | Result |
| --- | --- | --- |
| Four | ₹6,000 − ₹4,380 − ₹1,000 | ₹620 left |
| Five | ₹6,000 − ₹5,475 − ₹1,000 | ₹475 short |

Each month starts afresh. There is no cash carried forward and no withdrawal from a fund. The result illustrates a timing problem. It cannot establish what Leela can afford. The practice limits are ₹100 to ₹10,000 for a monthly SIP and ₹0 to ₹50,000 after essentials, in whole rupees.

## Boundaries and checks

- The lab uses invented prices and fixed response rules. It cannot recommend a fund, forecast returns, trade, approve a loan or issue a receipt. Gemini has no role in this exercise.
- Typing needs no provider key. Each `POST /api/invest` supplies the current example and returns an updated plan, calculations and a reply. The server does not need a stored conversation for the next request.
- Live browser voice uses Sarvam for speech recognition and synthesis. One `/ws/browser?invest=1&lang=en` connection holds the practice state. Hindi uses `lang=hi` and Malayalam beta uses `lang=ml`. There is no phone mode, Samjho replay recording or lender review entry. Never give real account details or codes.
- [Route tests](../tests/test_invest_routes.py) cover input limits, private replies, quiz retries, browser origins, signed browser identity and voice isolation with a stubbed speech worker. [Arithmetic tests](../tests/test_sip_math.py) independently recompute the monthly purchases. These checks do not measure live speech recognition in a noisy room.

For the underlying concepts, [AMFI explains regular investing and rupee cost averaging](https://www.amfiindia.com/investor/become-mf-distributor?zoneName=sip). A regular schedule cannot guarantee a profit. [SEBI explains the Riskometer](https://investor.sebi.gov.in/riskometer.html) used to communicate a scheme's risk level. The two fictional paths have no assigned risk rating.
