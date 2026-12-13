# Samjho · समझो

**She can get all five facts right and still say no.**

Samjho helps someone understand a weekly loan by phone before deciding. The caller hears the terms, explains them in their own words and can stop, ask for time or refuse. A separate review can stay open if someone asked for money.

[**Play the voice story**](https://samjho-production.up.railway.app/) · [**Try a conversation**](https://samjho-production.up.railway.app/stage?lang=en&loan=SAMPLE-JLG-50000) · [**Try the SIP lab**](https://samjho-production.up.railway.app/invest) · [Run locally](#run-locally) · [System design](#inside-one-turn) · [Evidence](#what-we-tested) · [All docs](#project-library)

[![Samjho opening screen. A violet fingerprint beside Her voice. Her choice. The story covers cash in hand, a fifth payment and two possible endings.](docs/visuals/voice-story.png)](https://samjho-production.up.railway.app/)

*Finalist · Scaler × Wispr Flow, India Runs on Voice · Bengaluru · 13 December 2026*

*Built by Adwaith R Nair · Hindi, English and Malayalam beta · [How the original prototype was built by voice](docs/FLOW_LOG.md)*

> **Try it safely.** All loans, scripted examples, illustrations and bundled voices are fictional. Use invented replies. The hosted demo supports a no-mic story and typed conversation. **Use mic** needs a working speech service and permission. Telephone dialling, recording and private replay are off on the public site.

**Scroll to explore** in [English](https://samjho-production.up.railway.app/?lang=en), [हिन्दी](https://samjho-production.up.railway.app/?lang=hi) or [മലയാളം](https://samjho-production.up.railway.app/?lang=ml). Scrolling is silent. Play the story for narration or open a conversation for live responses.

## One sentence, three outcomes

A borrower is offered ₹50,000. She knows she will receive ₹48,410 after deductions. She can also tell you exactly when and how much she would pay. Then, when asked privately, she says this.

> “I do not want this loan. The agent asked for five hundred rupees.”

| What did she understand? | What did she choose? | What still needs attention? |
|:---|:---|:---|
| **5/5** · All five terms matched. | **No** · Her refusal stands. | **Private review** · The separate payment report stays open. |

A perfect score cannot approve a loan. A staff member can rehearse how to protect the report without reopening the request. Samjho sends no complaint, schedules no call and moves no money.

### Try that exact conversation

Open [sample A in English](https://samjho-production.up.railway.app/stage?lang=en&loan=SAMPLE-JLG-50000). Select **Type instead**. Send each line separately when prompted. This example assumes the fictional caller has privacy.

| When Samjho asks | Reply |
|---|---|
| Permission to start | `Yes` |
| After it explains the terms | `I get 48410 in hand, 1590 deducted, 1095 every week, total 56940` |
| Whether the caller is alone | `Yes` |
| About any separate payment | `I do not want this loan. The agent asked for five hundred rupees.` |

![A fresh typed session with fictional terms ends in No. The five fact checks are green and the review remains open.](docs/visuals/five-and-no.png)

Select **Open signed receipt**, then **Try ₹5 more**. A reviewer can now compare a later quote against the saved weekly amount. Try changing the review status on a copy and restoring the original.

<details>
<summary><strong>Why can ₹1,100 be close enough in conversation, yet ₹260 too much on the receipt?</strong></summary>

The weekly recall check allows 1% rounding. Someone who says “about eleven hundred a week” can remember the amount quite well. The signed terms still say **₹1,095**. The browser compares whole rupees exactly.

| Weekly figure | Over 52 weeks |
|---|---:|
| Signed · ₹1,095 | ₹56,940 |
| Hypothetical quote · ₹1,100 | ₹57,200 |
| **₹5 difference** | **₹260 difference** |

![The verified receipt keeps the declined decision and review status while a local calculation projects the higher quote.](docs/visuals/receipt-check.png)

This is a projection over the same term. It establishes nothing about actual collections. The hypothetical quote stays in the browser. Editing the signed fields hides the comparison until verification succeeds again.

</details>

<details>
<summary><strong>What if she says ₹50,000 in hand? Try a correction.</strong></summary>

Start a new English session on A. After permission, say or type `Next`, then `I get 50000 in hand, 1590 deducted, 1095 every week, total 56940`. The other four facts can pass. Samjho should explain the difference between the amount offered and cash received. Answer `48410` when asked. Look for **4/5 first** and **5/5 after**. The decision is still open.

![One print shows a red payout, a yellow weekly amount and three green checks during a fictional typed conversation.](docs/visuals/focus-check.png)

In **Conversation** and **Focus view**, one violet thumbprint reacts to speech. Read the numbered lines from the centre out for cash, deductions, instalment, frequency and total. The five rings light up in sequence as the checks arrive. Green means exact. Red means a mismatch. Yellow marks an amount to revisit or a rounded answer. Text and symbols distinguish “Almost” (≈) from “Recheck” (?). A short arc remembers the first answer after a correction. Private decisions return to violet. The artwork uses no biometric data.

Try **₹1,094** when the statement says **₹1,095**. Samjho says “Almost correct” and reads back the exact instalment. The answer can earn recall credit while its ring stays yellow. The same rule works in Hindi, English and Malayalam beta.

For Hindi, try `pachaas hazaar haath mein` at the cash question, then `adtaalis hazaar chaar sau das`. For [Malayalam beta](https://samjho-production.up.railway.app/stage?lang=ml), use **Play example** to follow a correction one fact at a time.

</details>

<details>
<summary><strong>What changes when someone is listening, the caller hesitates or the line drops?</strong></summary>

Try [the reply lab](https://samjho-production.up.railway.app/lab?lang=en) with `I was told to say yes` and then `Yes`. Try again with a clear refusal. The lab holds the grades constant so you can see how the final words change the result. Its trials create no live review rows.

In a full conversation, uncertain privacy skips the private question. Recognised pressure can withhold agreement. A request for time differs from a refusal. A detected disconnect before a choice can close as incomplete. A crash can lose unsaved work. A callback flag never dials anyone automatically.

</details>

## The fifth Monday

Suppose ₹4,500 is available each month after essentials. Four instalments feel manageable. What happens when five Mondays fall in the same month?

[![The payment calendar for a fictional February and March 2027. Four payments leave ₹120, five create a ₹975 gap on 29 March.](docs/visuals/fifth-monday.png)](https://samjho-production.up.railway.app/guide?lang=en#calendar)

In the [loan guide](https://samjho-production.up.railway.app/guide?lang=en), pick **Payment calendar** or **Test me**. Start on 1 February 2027. The monthly budget resets, no holiday shifts or late fees are assumed, and changing the slider stays local. Practice never creates a loan decision.

| Fictional statement | Offered | Fee + insurance | In hand | Every week | Total repaid |
|---|---:|---:|---:|---:|---:|
| [A](https://samjho-production.up.railway.app/stage?lang=en&loan=SAMPLE-JLG-50000) | ₹50,000 | ₹1,000 + ₹590 | ₹48,410 | ₹1,095 × 52 | ₹56,940 |
| [B](https://samjho-production.up.railway.app/stage?lang=en&loan=SAMPLE-JLG-30000) | ₹30,000 | ₹600 + ₹400 | ₹29,000 | ₹685 × 50 | ₹34,250 |

**Try a missing ₹500.** On Conversation, open **Check a KFS** → **Example with one wrong figure** → **Check figures**. A Key Fact Statement showing ₹28,500 in hand on B leaves ₹500 unexplained. The checker refuses it. It checks arithmetic and whether the grader can distinguish the figures. It cannot authenticate a document or recalculate APR. Accepted custom weekly samples support Hindi and English by typing or operator-led phone call.

## Same price, different outcomes

> “If both funds start and finish at ₹100 a unit, will ₹1,000 a month give Leela the same result?”

Open the [SIP lab](https://samjho-production.up.railway.app/invest) and try **Compare** by voice or text. Leela puts in ₹12,000 over a year in each of two separate fictional scenarios. In month seven her ₹1,000 buys **14.29 units** at ₹70 on one path and **7.69 units** at ₹130 on the other.

[![A voice and text exercise. Two invented price paths meet at ₹100. Dip finishes at ₹14,223 and Rally at ₹10,546. Four loan payments fit the sample budget, five do not.](docs/visuals/sip-lab.png)](https://samjho-production.up.railway.app/invest)

| Say this in English | Or try Hindi | Watch what changes |
|---|---|---|
| `Market crash` | `गिरावट दिखाओ` | Both fall to ₹80 after the last purchase. Both lose money, finishing at ₹11,378 and ₹8,436. |
| `Check my budget` | `बजट बताओ` | In a new example with ₹6,000 after essentials, the SIP and four instalments leave ₹620. A fifth creates a ₹475 shortfall. |
| `Quiz me` | `सवाल पूछो` | Say yes to guaranteed profit. Hear the correction, then explain what a lower price buys. |

[Open the Malayalam SIP lab](https://samjho-production.up.railway.app/invest?lang=ml). Try `മാസം രണ്ടായിരം രൂപ`, `വിപണി ഇടിഞ്ഞാൽ`, `ബജറ്റ്` and `ചോദ്യം ചോദിക്കൂ`. The quiz accepts `ഇല്ല` and `കൂടുതൽ യൂണിറ്റ്`. Say `നിർത്തൂ` to finish. [Hindi practice](https://samjho-production.up.railway.app/invest?lang=hi) is also available.

A systematic investment plan (SIP) makes contributions on a schedule. Fund values can fall. The lab illustrates the arithmetic with invented prices. It cannot choose a fund, place an order, forecast returns or change a loan record. [Full worked example, assumptions and sources](docs/SIP.md)

## Inside one turn

A caller can say several facts in one breath. For Hindi and English, Samjho uses the current question, nearby words and the sample statement to decide what each number means. It preserves both the first answer and the latest result. Malayalam beta asks one fact at a time and requires explicit agreement beyond a bare yes.

```mermaid
flowchart TD
    A["Phone · Twilio"] --> C["Pipecat + Sarvam speech"]
    B["Browser mic"] --> C
    C -->|Transcript| D["FastAPI · Session for this loan and language"]
    T["Typed reply"] --> D
    D --> G{"Can she explain the five facts?"}
    G -->|Miss or ambiguity| R["Revisit the missing detail"]
    R --> D
    G -->|Facts checked| P["Privacy check and separate choice"]
    D -->|Refusal or interruption| S["Seal record"]
    P --> S
    S --> E["Signed receipt"]
    S --> Q["Staff review"]
    E --> V["Verify and compare locally"]
    Q --> H["Rehearse a safe next step"]
    classDef core fill:#093934,color:#fff7df,stroke:#51b8a8
    classDef choice fill:#ffda94,color:#202317,stroke:#bf792c
    class D,S,E,Q core
    class G,P choice
```

*Simplified live path.* A session can also end when a gap remains after repeated explanations. Signing can be unavailable. The full [architecture](docs/ARCHITECTURE.md) includes the phone sequence and the separate practice paths.

| Question | How it works | Read the implementation |
|---|---|---|
| What did she say? | Browser audio uses 16 kHz PCM. A configured outbound Twilio call carries 8 kHz audio. The browser pauses input during playback. A phone reply can need a recheck if the prompt had barely started. | [Voice](app/voice.py) · [Phone](app/phone.py) |
| Which number was that? | Parse digits, English, Devanagari and Roman Hindi. Read a joined `fiftyseven` like `fifty seven`. Separate ₹50,000 offered from ₹48,410 received. A question or a denied amount can need clarification. | [Number parser](app/hi_numbers.py) · [Grader](app/grade.py) · [Tolerances](app/loan.py) |
| What if she asks a question? | Fixed answers cover common terms. For unfamiliar Hindi or English questions, optional Gemini can select a known topic. Only app-written replies using the current statement can be spoken. Missing terms can stay open for a person. Code owns grading and decisions. | [Answers](app/answer.py) · [Session](app/flow.py) · [Malayalam](app/malayalam.py) |
| Where does the result go? | Keep the full record on the worker, sign a smaller receipt when possible and show scoped results in Review. New sessions and synthetic cases are counted separately. | [Ledger](app/record.py) · [Receipts](app/receipts.py) · [Review](app/records.py) |

### Three views of the same session

| View | What it can tell you | Where its evidence ends |
|---|---|---|
| Conversation | What the transcript contained, which checks passed and how the answer changed. Select a fact to see the rule. | Speech recognition can mishear a number or miss a refusal. A matched phrase cannot prove understanding tomorrow. |
| [Receipt check](https://samjho-production.up.railway.app/proof) | Whether the issuer signed these figures, scores, choice, record seal and review status at close. | The server signs the summary. A signature cannot prove identity, free choice or that staff acted. The receipt omits the transcript and reason for review. |
| [Staff review](https://samjho-production.up.railway.app/lender) | Which terms caused trouble, who refused and which action matches the record. Try **Test a staff decision**. | A plain refusal can also show **Needs a person**. Only the case details distinguish a private hold. The exercise contacts nobody. |

<details>
<summary><strong>How to check a record or receipt independently</strong></summary>

The full record links turns and summary fields with SHA-256. This is tamper-evident. Someone who can rewrite the entire chain could recompute it. An Ed25519 signature on a separate receipt lets a verifier check the original seal against an independently trusted issuer key.

On Conversation, **Verify original** and **Edit one word** send a record copy to the server. On Receipt check, opening a saved receipt verifies it locally against the current server key. The two circular patterns illustrate the hash change. The signature determines the verdict.

Save fictional files under the example names below. For independent verification, obtain the issuer’s public key separately. Use the full record only if authorised.

```sh
python scripts/verify_record.py record.json
python scripts/verify_receipt.py receipt.json --key public.txt
python scripts/verify_receipt.py receipt.json --key public.txt --record record.json
```

A temporary signing key lasts one worker lifetime. After a restart an earlier receipt needs the original public key. Older receipt versions omit review status. An invalid persistent key disables signing. [Security and retention](docs/SECURITY.md) covers the trust limits.

</details>

## What we tested

| Evidence | Result | Scope |
|---|---|---|
| Python suite | **3,824 tests** passed | Rules, sessions, browser access, simulated telephony and failure handling. |
| [Labelled evaluation](eval/run_eval.py) | **71/71** checks on **53** invented replies, zero false passes on this set | Sample A fact recognition. No microphone, consent or Malayalam evaluation. |
| Browser logic | **20** Node tests passed | Microphone lifecycle, attempt tally, calendar and receipt comparison. |
| [Fresh off-script review](docs/TESTING.md#off-script-review) | **28/35** on first exposure, **35/35** after fixes | The second run measures regression coverage. |
| November handset role-plays | **15 calls**, four Indian mobiles, 61 minutes. Median reply **1.35 s** over 38 turns on 30 November. | Earlier prototype, volunteers using fictional terms. One participant moved from **2/5 to 5/5** and refused. |
| SIP speech | Generated English, Hindi and Malayalam prompts completed seven turns locally. An earlier hosted English run missed two commands. | Scripted browser audio, with speech recognition variability. No room microphone, telephone or human outcomes. |
| V2 speech | Generated Malayalam audio completed a correction and refusal. Other attempts exposed split amounts and lost connections. | Synthetic speech over the browser transport. Physical phones and unfamiliar listeners require separate trials. |

[CI runs](https://github.com/Adwaith-R-Nair/Samjho/actions/workflows/ci.yml) cover Python and Node tests, evaluation and a keyless Docker boot including a SIP calculation. See the [reproduction steps](docs/TESTING.md), [failure history](bugs.md) and [build log](docs/BUILD_LOG.md). No lender partnership, borrower outcome study or verified cost saving is claimed.

## Who would use this?

The first proposed buyer is a microfinance lender’s operations or training team. The caller can use a basic phone. Staff can see where an explanation failed without making a borrower read a dashboard.

The [NCAER study for MFIN, pp. 84 to 85](https://ncaer.org/wp-content/uploads/2026/04/MFIN-NCAER_Study_2026.pdf#page=84) reports much stronger recall of instalments than of processing fees. The study motivates the question. Samjho checks combined deductions in the moment. A field test would need to measure later recall separately.

**A pilot worth running.** Compare the current verification call and a teach-back call using the same fictional terms. Have an independent interviewer check recall the next day. Include retries, failed starts and staff minutes in the cost per completed check. Count a completed refusal as a successful check. Track missed concerns and unnecessary escalations separately.

In **Review → What to explain again**, choose a term, compare two spoken explanations and play one at random for a new listener. The 20 wording clips complement 48 guide clips. Facilitator marks and editable cost estimates stay in that tab. These exercises measure immediate recall only. [Pilot design](docs/PILOT.md)

**Next product question.** Could the borrower call back privately and check a new quote against the original terms by voice? Today staff can perform that comparison in the browser. Independent access needs identity checks, safe use on shared phones, trusted key custody and a confidential route for disputes. [Roadmap](docs/ROADMAP.md)

## Run locally

Use a clean checkout. A single worker holds the active sessions, signing identity and review queue. No provider key is required for the story, typing, sample audio, seeded walkthroughs or local receipt checks.

```sh
git clone https://github.com/Adwaith-R-Nair/Samjho.git
cd Samjho
docker compose up --build
```

Open [the story](http://127.0.0.1:7860/) or [the English conversation](http://127.0.0.1:7860/stage?lang=en&loan=SAMPLE-JLG-50000). Keep one hostname and tab throughout a session. Use **Type instead** for fresh input or **Play example** for a labelled walkthrough. The [classic screen](http://127.0.0.1:7860/classic) remains available and uses some external resources. Stop with `docker compose down`.

<details>
<summary><strong>Python 3.11, development and tests</strong></summary>

From the project root, create the environment and activate it for your shell.

```sh
python -m venv .venv
```

- PowerShell · `.\.venv\Scripts\Activate.ps1`
- macOS or Linux · `source .venv/bin/activate`

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m eval.run_eval
python scripts/build_guide_audio.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 7860
```

Run the browser logic suite from a separate terminal with Node 22.

```sh
node --test tests/browser_voice.test.cjs tests/calendar.test.cjs tests/receipt-comparison.test.cjs tests/rehearsal.test.cjs
```

The [browser walkthrough](docs/TESTING.md#repeat-the-browser-checks) also requires Chrome, Playwright and axe-core. For an occupied port, change the Uvicorn port or the host side of the Compose mapping. For a hosted deployment compare the `X-Samjho-Revision` header on [health](https://samjho-production.up.railway.app/healthz) against the first 12 characters of the commit, then [check a real browser session](docs/TESTING.md#check-the-public-build).

</details>

<details>
<summary><strong>Browser microphone, optional questions and telephone setup</strong></summary>

Copy [.env.example](.env.example) to an untracked `.env` only if you need provider services. Keep secrets out of the browser, repository and URLs. Restart after changes. Services can incur charges.

| Capability | Setup |
|---|---|
| Browser microphone | Set `SARVAM_API_KEY`. Use localhost or HTTPS and grant mic permission. Wait for the prompt to finish. If audio fails, start a fresh typed session. |
| Extra questions | Optional `GOOGLE_API_KEY` for selected Hindi and English questions. The application can work without it. |
| Operator phone test | On a separate controlled worker set the speech key, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, a strong `JUDGE_TOKEN` and `PUBLIC_BASE_URL` for the reachable HTTPS endpoint. Enable India calling on the provider account. Enable `CALLS_ENABLED` only during an authorised test. Keep `RECORDING_ENABLED=false`. |
| Persistent receipt issuer | Optional `SAMJHO_SIGNING_KEY` from secret storage, a base64-encoded 32-byte Ed25519 seed. Distribute public keys independently. |

For a short-lived operator setup, one option is `cloudflared tunnel --url http://127.0.0.1:7860`. Use its HTTPS origin for the operator service and keep the tunnel address private. Read [access limits](docs/SECURITY.md) before exposing a worker. The reviewer code gates calls, custom statement checks and full review access. It does not guard browser speech spend.

Default call limits are two concurrent, 40 daily overall, three per IP per hour and three per number per day with a 30-minute cooldown. The optional `MY_PHONE_NUMBER` and `SUPERVISOR_PHONE_NUMBER` skip per-number and IP limits. They do not restrict calls to those numbers. Global caps still apply. [Call limits](app/limits.py)

Use the [real phone rehearsal](docs/TESTING.md#real-phone-rehearsal), including permission, failed starts, actual hang-up and shutdown. The public demo keeps dialling disabled.

</details>

### Data boundaries

Stay with fictional details. A transcript can contain anything a person volunteers. Live voice uses Sarvam, outbound calls use Twilio and optional questions can reach Gemini. A shared device may be unsafe for a private question. Do not project private replies. Close shared tabs and handle exports carefully.

The ordinary queue and viewer identity reset on restart. Optional encrypted [recovery](docs/RECOVERY.md) keeps a limited staff instruction. It cannot restore a session or prove anyone followed up. Recording is off by default. The application restricts demo playback to a separately configured local folder and direct loopback access. This is a prototype without lender integration, identity verification or production grievance handling.

## Project library

| To understand | Start here |
|---|---|
| Product, users and assumptions | [Requirements](docs/PRD.md) · [User stories](docs/USER_STORIES.md) · [Roadmap](docs/ROADMAP.md) |
| Investment education | [SIP questions, examples and arithmetic](docs/SIP.md) |
| A turn from speech to evidence | [Architecture diagrams](docs/ARCHITECTURE.md) · [High-level design](docs/HLD.md) · [Detailed design and API contracts](docs/LLD.md) |
| Reproduction and field testing | [Testing](docs/TESTING.md) · [Pilot method](docs/PILOT.md) · [Recovery drill](docs/RECOVERY.md) |
| Handling sensitive data | [Security boundaries](docs/SECURITY.md) · [Session file rules](replays/README.md) |
| What broke and how it changed | [Bugs and fixes](bugs.md) · [Build log](docs/BUILD_LOG.md) · [Wispr Flow history](docs/FLOW_LOG.md) |

[MIT licence](LICENSE) · [Bundled font licences](web/print)
