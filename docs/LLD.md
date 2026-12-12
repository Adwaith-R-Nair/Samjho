# Samjho: low-level design

Module by module, as committed. Anything not built is marked **Planned** with its roadmap step
([ROADMAP.md](ROADMAP.md)). Architecture overview: [HLD.md](HLD.md).

## 1. Repository map

| Path | Purpose | Status |
|---|---|---|
| `app/main.py` | FastAPI app, routes, in-memory typing sessions | Built |
| `app/config.py` | Optional settings and feature status | Built |
| `app/flow.py` | `Session` state machine, `yes_no()` | Built |
| `app/answer.py` | Answers to her questions: fixed intents, fenced Gemini, `warm()` | Built |
| `app/grade.py` | `assign()`, `_join_split_amounts()`, `judge()`, `_status()`, `grade()`, `Evidence`, `Verdict` | Built |
| `app/hi_numbers.py` | Number, schedule, count and duration parser | Built |
| `app/loan.py`, `app/loans.py` | Loan data, tolerances, checks, two samples and a bounded registry for typed statements | Built |
| `app/lines.py`, `app/numwords.py` | Every spoken line in Hindi and English; amounts as Hindi words | Built |
| `app/record.py` | `Ledger`, `verify()`, `verify_record()` | Built |
| `app/voice.py`, `app/browser_serializer.py` | Pipecat pipeline with browser and phone profiles; browser wire format | Built (phone proven on 15 real calls) |
| `app/phone.py`, `app/limits.py` | Call desk, watch hub, one-time tokens, hang-up from the page; call limits | Built (proven on 15 real calls) |
| `app/recording.py` | `Recorder`, `mask_numbers()`, `list_replays()`, `has_replays()`, `replay_file()`, `read_events()` | Built |
| `web/` | `index.html`, `app.js`, `voice.js`, `mic-worklet.js`, `phone.js`, `replay.js`, `style.css`, `js/voicefield.js` (thumbprint shader; `attach({samjho, her})` takes AnalyserNodes, idle breathing without them), `js/landing.js` (intro, scroll story, view choreography), `js/livefx.js` (`window.samjhoFx`: fact rings, leaders, the number effect on a 2D canvas, the seal), `js/voicenotes.js` (`window.samjhoNotes`: live waveforms from the analysers in voice.js and replay.js, her live note while the mic is open, the phone print driven from call events), `audio/her-teachback.m4a` (one AI stand-in borrower clip, Sarvam TTS); vanilla JS, no build step | Built |
| `eval/run_eval.py`, `eval/synthetic.jsonl` | False-pass evaluation over 53 synthetic phrases | Built |
| `scripts/verify_record.py`, `scripts/voice_smoke.py`, `scripts/call_smoke.py` | Seal checker; live browser-voice smoke test (`--record` also checks a replay written under `scratch/replays`); phone smoke test (live or `--simulate`) | Built (not run in CI: they need keys) |
| `tests/` | 1139 tests, all passing at the time of writing | Built |
| `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml` | Image, one-command start, CI | Built |
| `replays/` | Consented recorded sessions for the replay tile; `replays/README.md` states the consent rule and what is stored | Built; no consented session published in the repository yet |

## 2. `app/loan.py` and the grading rules

`Loan` is a frozen dataclass: `loan_id, lender, sanctioned, processing_fee, insurance, instalment, frequency
("weekly" or "monthly"), instalments, total_repayable, apr_percent, grievance_contact, insurance_cover, extra`.
`insurance_cover` is what the insurance covers as the KFS states it (Hindi, English), or `None`; Samjho describes
the cover only when the loan states it, otherwise it gives the cost and notes the question for the lender.
Derived: `deductions = processing_fee + insurance`, `cash_in_hand = sanctioned - deductions`.

`SAMPLE_LOAN` (synthetic): id `SAMPLE-JLG-50000`, sanctioned 50,000, fee 1,000, insurance 590, instalment 1,095,
weekly, 52 instalments, total 56,940, APR 32.8%.

`SECOND_LOAN` is synthetic too. Its ID is `SAMPLE-JLG-30000`. Fee 600 and insurance 400 leave 29,000.
Fifty weekly payments of 685 total 34,250. The stated APR is 35.0%. Browser mic and guided examples always
use the first loan. The stage picker applies to typed and phone sessions.

- `GET /api/loans` lists the two samples. `POST /api/kfs/check` takes fields for a synthetic loan, limited
  to 16 KiB. A configured judge code is required. Positive whole amounts, payout plus deductions, repayment
  total and APR presence and range are checked. APR is not recalculated.
- A schedule outside 48 to 56 weekly payments, a small last-payment difference, repayments no greater than
  payout, identical spoken figures or unsupported deductions require human review. Deductions must fit the
  grader's 20% cap and keep the full amount outside the cash tolerance. The four graded amounts must be more
  than 5% apart relative to the smaller one. Each must pass the grader in Hindi words, English words and digits.
- Refusal gives reasons, no loan token and no call. A valid statement gets a random token. The oldest of 50
  typed statements expires on insertion. Only the two built-in loans appear in public listings.
  `POST /api/text/start` and `POST /api/call` accept a sample ID or token in `loan`. Omission selects
  the first sample. An unknown selection returns 404. The call desk holds the chosen Loan while the call rings.
- For the second sample and typed loans the first entry seals the source, statement fields including APR as
  text, and SHA-256 of the fields. The default entry is unchanged. Typed proposals show a short hash in the
  review queue so the lender name and proposal ID stay out of the shared view.

`FACTS = ("cash_in_hand", "deductions", "instalment", "frequency", "total")`, also the order in which the flow
asks about or repairs facts. `truth(loan, fact)` returns the true value (`"total"` maps to `total_repayable`).

### Tolerances
Gap is relative: `gap = |said - truth| / truth`. `TOLERANCE[fact] = (green_max, amber_max)`.

| Fact | True value | Green if gap <= | Amber if gap <= | Otherwise | Worked examples |
|---|---|---|---|---|---|
| cash_in_hand | 48,410 | 1% | 3% | red | 48,000 green; 47,000 (2.9% short) amber "almost"; 50,000 is 3.3% off: red. "pachaas hazaar" is flagged (pachaas/pachpan), but 55,000 is also red, so it stays red |
| deductions | 1,590 | 2% | 40% | red | 1,590 and 1,600 green; 1,500 amber; 1,000 or 590 said alone: amber "named only one deduction" |
| instalment | 1,095 | 1% | 12% | red | 1,100 ("gyarah sau") green; 1,052 (misheard on a real call, once green) and 1,000 amber |
| total | 56,940 | 1% | 8% | red | "pachaas hazaar" for the total: 50,000 is red but 55,000 is amber, so it is asked again (amber "unclear word, confirm") |
| frequency | weekly | exact match | n/a | red | "har mahine" (monthly) red |

Before the bands: a self-correction ("नहीं नहीं", "no wait", "matlab", "galat") makes the later value her answer; a number she negates ("48,410 nahi") or echoes from Samjho ("aapne bola ...") is dropped; two amounts for one fact that would grade differently, with no correction between them, are amber "said two different amounts" (`_grades_apart`). The schedule is read from what she says after her last correction.

### `_status(loan, fact, value, parts) -> (status, reason)`
1. Gap within green: `green`.
2. Deductions said as one part equal to the fee (1,000) or the insurance (590): `amber`, "named only one deduction".
3. Gap within amber: `amber`, "close but not exact".
4. Otherwise `red`, "does not match the loan".

### `judge(loan, fact, ev) -> Verdict`
1. No evidence: `grey`, "not said".
2. Frequency: `green` if `ev.value == loan.frequency`, else `red` ("said monthly").
3. Amounts: `status = _status(value)`. If the parser marked the number not confident and any alternative reading
   gets a different status, return `amber`, "unclear word, confirm" (she is asked again; fail closed). Otherwise
   return `status`.

The tenure (52 weeks) is not graded as a separate fact. Counts such as "52 hafte" are excluded from rupee amounts.

## 3. `app/grade.py`

- `Evidence(fact, value, quote, confident=True, alternatives=(), guessed=False, parts=1)`: `value` is a number
  for amounts and a string for frequency; `quote` is her exact words; `guessed` marks assignment by size alone;
  `parts` counts summed deduction amounts.
- `Verdict(fact, status, said=None, quote="", reason="")`: `status` is `green`, `amber`, `red` or `grey`
  (`app/flow.py` adds `unclear`).

### `assign(text, loan, target=None) -> dict[str, Evidence]`

An isolated four or five digit run can answer an amount question. Cash and total also accept a two-digit
group followed by a full stop, a space and three digits. Cash accepts the sanctioned amount less a spoken cut.
Two bare figures assigned only by size need context. Conflicting alternatives prompt a recheck. When checking
another fact, a weak mention of a week or month gives no schedule credit. Filler replies consume no repairs.
After three, the fact stays as last heard, is skipped by `_next()`, and gets a callback.
1. `parse_numbers(text)`; drop counts: value <= 120 directly followed by a count word (hafte, week, mahine, month,
   kisht, instalment, baar, Devanagari forms). Then `_join_split_amounts(text, numbers)`: speech-to-text sometimes
   cuts one spoken amount at a pause ("ek hazaar pachaanve" came back as "1000. 95" on the first real call). When
   only spaces, full stops or the danda sit between two numbers (`_SPLIT_GAP`), the first is a round thousand
   (or, if not, a round hundred) and the second is a whole number smaller than that unit, they become one number
   (1,095) with no alternatives, confident only if both parts were. A comma is a list: "1000, 95" stays two.
2. For each number, take the nearest cue word within 32 characters, **inside the same clause only**. `_CLAUSE`
   splits on `, ; : . ! ?`, the danda `।`, and the words aur, and, phir, fir, then (और, फिर). So in
   "har hafte 1095 dena hai, kul 56,940" the word "kul" belongs to 56,940. Cues (`CUES`, Latin and Devanagari):
   cash in hand (haath, hand, milega, aayenge, nakad), deductions (kat, fee, bima, insurance, charge), instalment
   (kisht, emi, bharna, bharne, jama, dena, har hafte, har mahine, weekly, monthly), total (kul, total, milakar,
   wapas, lauta).
3. The answering rule: she is *answering* when `target` is set, is not frequency, and this is the only number.
   No cue: if answering, it answers `target`; otherwise it goes to the amount fact whose true value is closest, if
   within 45% (`_closest_by_size`, `guessed=True`); else it is dropped. With a cue for another fact: if answering
   and the number is closer to `target`'s value than to the cued fact's (`_gap(loan, fact, value)`, the relative
   gap), it answers `target` ("56,000 kisht" asked for the total goes to the total).
4. Deductions: numbers cued to deductions are summed (quote "a + b", `parts=n`), ignoring any above 20% of the
   sanctioned amount (`_MAX_DEDUCTION_SHARE`). Other facts: the first number said wins, except that a number placed
   only by size (`guessed`) gives way to a later number with her own cue word for that fact. In "50,000 mein se
   1590 kam, baaki 48410 haath mein" the 50,000 is guessed as cash in hand and 48,410 "haath mein" replaces it. A
   cued wrong answer is never replaced by a guess, so "pachaas hazaar haath mein" still counts and stays red.
5. Frequency: `parse_frequency(text)`; the quote is her own words for it (`_freq_quote`: "mahine nahi, har hafte"
   quotes "har hafte", not our label "weekly").

### `grade(text, loan, target=None) -> dict[str, Verdict]`
Verdicts only for facts she spoke about; if `target` is given and not mentioned, a `grey` verdict for it.

## 4. `app/hi_numbers.py`

Deterministic and pure (no I/O, no network, no model calls). Input is code-mixed speech-to-text: Devanagari,
romanised Hindi with spelling variants, English number words, digits (any grouping, Devanagari digits), currency
and filler words.

| Name | Contract |
|---|---|
| `ParsedNumber` | Frozen: `value` (float), `raw` (exact substring), `start`, `end` (offsets in the input), `confident` (False if a known confusion pair could flip it), `alternatives` (other values that still compose) |
| `normalize(text) -> str` | One character in, one out, so spans stay valid |
| `parse_numbers(text) -> list[ParsedNumber]` | All numbers in reading order; unclear words are skipped, never guessed |
| `parse_frequency(text) -> str or None` | `"weekly"`, `"monthly"`, `"fortnightly"`, `"daily"` or `None`. Negated cues dropped; strong cues ("har hafte", "weekly") beat bare period nouns; "52 hafte" is a duration, not a schedule |
| `parse_count(text)`, `parse_duration(text)` | Number of instalments; first "number period" phrase |

Composition: spelling keys into one lexicon; saade, sava, paune fuse with the next number (+0.5, +0.25, -0.25);
dedh 1.5, dhai 2.5; weak words (ek, do, saath "with") count only before a multiplier, currency word or unit noun;
groups compose greedily as [unit] [sau [unit]] then hazaar, lakh, crore in falling order. Confusion pairs
(pachaas/pachpan, saath/saat, sattar/satrah, fifteen/fifty and others) are re-evaluated with the swapped word.
Known limits are listed in the module docstring (for example, "aur" never joins two numbers).

## 5. `app/flow.py`

### `yes_no(text) -> bool | None`
Yes (haan, ji, yes, ok, theek, bilkul, sahmat, Devanagari forms) or no (nahi, na, no, mat, Devanagari forms);
if both appear, the first wins ("nahi, kisi ne nahi maanga" is no). Neither: `None`. A negated yes-word ("sahmat
nahi", "theek nahi", "don't agree") is always a no; a polite "na" after a request verb ("kijiye na") is ignored.

### `consent_answer(text) -> bool | None`
Yes or no to starting or to the loan, read more carefully: idioms such as "koi baat nahi" and "no problem" are not
a no; "ji nahi" and a clear refusal ("nahi lena", "don't want") win over any yes; a question, or a yes and a no in
one answer, is `None` (asked again); a no counts only when the answer starts with it or is at most four words.

### `Session`
`Session(loan=SAMPLE_LOAN, lang="hi", recording=False)`; `lang` is `"hi"` or `"en"`; `recording` is True only for
a session saved as a consented replay. Fields: `id` (12 hex characters), `recording`, `state`,
`verdicts`, `rounds`, `first_answer` (status of her first answer per fact), `asked`, `target`, `questions` (for
the lender), `questions_asked`, `extra_money_reported`, `private_asked`, `consent`, `ledger`,
`numbers_in_english`, `repeats`, `teachback_help`, `unclear`, `coached`, `consent_rechecked`, `afford_flagged`.
`MAX_ROUNDS = 2`, `MAX_QUESTIONS = 5`, `MAX_REPEATS = 2`, `MAX_TEACHBACK_HELP = 2`, `MAX_UNCLEAR = 3`.

- `start()`: logs `session_start` (with `recording`), calls `answer.warm()` (opens the Gemini connection in the
  background if a key is set), enters `consent`, says `lines.intro(self.recording)`.
- `hear(text)`: logs `heard`, dispatches to `_on_<state>`, returns the events. Empty text: "did not catch that".
  After `done`: `[]`. May take up to about 3 s in `explain` when Gemini is asked; the voice channels call it in a
  worker thread.
- `nudge()`: after a long silence on the phone, logs `nudged` and says `lines.still_there(state)`.
- `abandon(reason)`: the line dropped or timed out; logs `abandoned`, opens a CALLBACK, sets consent `incomplete`
  and seals the record.
- `record()`: section 8.
- `_fact(v)`: converts a whole-number `said` to `int` before logging (so the record is written the same by Python
  and by a browser), records the first status per fact in `first_answer`, logs a `verdict`, emits `fact`.

### State machine

| State | Input | Transition | Outputs (events, ledger) |
|---|---|---|---|
| (new) | `start()` | to `consent` | `state`, `say` intro |
| any | empty text | stay | `heard`, `say` "did not catch" |
| `consent` | yes | to `explain` | `state`, 4 `say` lines (amount and cuts, weekly instalment for 52 weeks, total, "ask or say next") |
| `consent` | no | to `done` | `say` not started; consent `not_started`; `record` |
| `consent` | unclear (a question or a long confused sentence is never a no) | stay | `say` the start question again (`lines.ask_to_start_again`) |
| any but `done` | asks for the numbers in English, or says the numbers make no sense (`_ENGLISH_ASK`, Hindi sessions) | stay | ledger `numbers_in_english`; every amount is spoken in English inside the Hindi lines from now on; at `consent` the start question is asked again, later the loan is explained again before the current question |
| `teachback` to `final_consent` | "kya bola?", "I couldn't hear" (`_SAY_AGAIN`, no digits) | stay | `say` "of course, again:" and the last question |
| `explain` | before fixed answers, at least three facts including cash or total with its own cue (`guessed=False`), no question or initial move-on word | to `teachback` | ledger `early_teachback`, pass the same text to `_on_teachback` without spending a question |
| `explain` | no fixed answer, a move-on word ("aage", "theek", "samajh", "nahi") and no question word | to `teachback` | `state`, `say` teach-back prompt |
| `explain` | answered by a fixed intent or by Gemini | stay (or `teachback` if this was question 5; "say it again" does not count) | ledger `answered` (question, source `fixed` or `gemini`), `say` answer, then `say` "any other question?" or `say` "good questions, let us move on" and the teach-back prompt |
| `explain` | a question with no answer | stay (or `teachback` if question 5) | ledger `question_for_lender`, `say` "the lender will answer; I have noted it", then as above |
| `explain` | a statement with no answer and no question word | to `teachback` | `state`, `say` teach-back prompt |
| `explain` | a third "say it again" (`MAX_REPEATS = 2`) | to `check`, then `_next()` | ledger `one_by_one`, `say` "let us take it one thing at a time"; small questions replace the long paragraph |
| `teachback` | a question or "say it again" with no fact in it (at most `MAX_TEACHBACK_HELP = 2`) | stay | `say` the answer (or noted for the lender), then `say` "now your turn" |
| `teachback`, `check` | someone else answering for her (`_COACHED`) | stay | not graded, `say` "I would like to hear it from you", the same question; the second time `case` CALLBACK |
| `teachback` | her explanation | to `check`, then `_next()` | `fact` per fact she mentioned, `say` praise (no score read aloud); a question inside it is answered from the fixed answers |
| `check` | answer | `_next()` | `fact` for the target, and for any other mentioned fact not already `green` or `unclear` (`_on_check`: a fact closed for a callback is not graded again, so the callback is not announced twice); a right answer to the target gets `say` praise (`lines.well_done`, four rotating phrases) |
| `check` | a question with no fact in it | stay | `say` the fixed answer (or noted for the lender), then the same question again |
| `check` | "I can't / too hard / you tell me" (`_CANT`) | `_next()` | the repair opens with `lines.no_pressure()` instead of repeating the same line; a close answer opens with "almost", a second repair with "once more" |
| `check` | every fact green or `unclear` | to `alone` | `state`, `say` "a private question is next: are you alone right now?" |
| `alone` | alone ("akeli hoon", "koi nahi hai", yes) | to `private` | `state`, `say` private question |
| `alone` | someone near ("pati paas mein", "officer saath hain", "akeli nahi", "baad mein", no) or 3 unclear | to `final_consent` | ledger `private_skipped`, `case` CALLBACK, `private_asked` False, `say` "I will not ask it now" |
| `explain`, `teachback`, `check`, `alone` | a strong demand (`_STRONG_DEMAND`: chai pani, rishwat, warna, an officer and an amount) | stay | `case` HOLD_REVIEW at once, `say` "this goes to the grievance officer", then the last question again |
| `explain` to `private` | a worry about paying (`_AFFORD`, not an "agar/if" question) | stay | `case` AFFORDABILITY_REVIEW once, `say` the 50%-of-income rule; in `teachback`/`check` her words are still graded |
| `private` | a concrete demand (`_DEMAND`) even after "nahi nahi" counts as yes; "kisi ne nahi", "sab theek", "ji nahi" are no; her own promise ("maine vaada kiya") is not theirs | as below | as below |
| `private` | someone telling her what to answer ("बोलो नहीं", `_COACHED_NO`) | to `final_consent` | as for "someone near" at `alone`: `private_skipped`, CALLBACK |
| `private` | yes | to `final_consent` | `case` `HOLD_REVIEW`, `say` thanks (goes to the grievance officer); a threat adds `say` "nobody may threaten you", a promised gift adds `say` "no gift comes with this loan, only the KFS is true"; `state`, `say` consent question |
| `private` | no | to `final_consent` | `say` thanks, `state`, `say` consent question |
| `private`, `final_consent` | unclear | stay | `say` "did not catch" (at `private`, a question such as "kya matlab?" gets the question in plainer words, `lines.private_explain`) |
| `final_consent` | a question or "say it again" | stay | `say` the answer (or noted for the lender), with "I hear you" first if she is upset (`_UPSET`), then `say` the consent question again. Never sealed while she is still asking |
| `final_consent` | listening cue without explicit agreement | stay until the unclear limit | log `listening_not_consent` and ask `consent_again` |
| `final_consent` | wants time or family ("pooch ke", "let me think"; `_DEFER`) | to `done` | `case` CALLBACK, consent `deferred` |
| `final_consent` | says she cannot pay (`_AFFORD`, not an "agar/if" question) | to `done` | `case` AFFORDABILITY_REVIEW, consent `deferred` |
| `final_consent` | a yes someone else is giving (`_COACHED`) | stay once, then `done` | `say` "this decision is yours alone"; the second time `case` CALLBACK, consent `not_given` |
| `final_consent` | a tired, forced or conditional yes (`_RESIGNED`, `_CONDITION`, `_UPSET`) | stay once, then `done` | `say` "saying no is completely fine"; the same again gives `case` CALLBACK, consent `not_given` |
| `final_consent` | a free, clear yes / a no ("ji nahi", "nahi chahiye" win over any yes) | to `done` | ledger `consent` (`given` or `declined`, her words), `say` the recap (`lines.recap`: the three numbers and where to complain), `say` sealed or declined, `record` |
| `consent`, `alone`, `private`, `final_consent` | `MAX_UNCLEAR = 3` unusable answers in a row | a kind exit | consent: `not_started` + CALLBACK; alone: private question skipped + CALLBACK; private: CALLBACK, on to consent; final: `not_given` + CALLBACK |
| `consent` | "not now", "busy", "call later" (`_LATER`) | to `done` | consent `later`, `case` CALLBACK |
| any but `consent` | a stop aimed at Samjho (`_STOP_ASK`), unless she also asks to go on (`_KEEP_GOING`) or, at `final_consent`, gives a clear answer | to `done` | consent `stopped`, `case` CALLBACK |
| any | `Session.abandon(reason)` when the line drops or times out (`Brain.abandon`) | to `done` | ledger `abandoned`, `case` CALLBACK, consent `incomplete`, `record` |
| `done` | anything | stay | nothing |

`_next()` walks `FACTS` and acts on the first fact not `green` or `unclear`:
1. `grey` and never asked: probe question (`lines.PROBE`), set `target`. Return.
2. Fewer than 2 repairs: repair quoting her words with the true figures, then a fresh recheck question
   (`lines.RECHECK`). Return.
3. Otherwise: `fact` `unclear`, `case` `CALLBACK`, `say` "someone from the lender will call you". Continue.
Then: `target = None`, enter `alone`, ask whether she is alone (`lines.alone_check`).

Every move to `done` from `final_consent` goes through `_decide()`, which logs `consent`, says the recap and then
the closing line. The other endings (not started, call later, stopped, dropped) do not say the recap.

## 6. `app/answer.py`

`answer(text, loan) -> (line or None, source)` with source `"fixed"`, `"gemini"` or `"none"`:
1. `fixed_answer()`: regex intents written by us, checked in order: is there a better loan (`better_loan`), how
   the total is made (`how_total_is_made`), a longer plan (`longer_plan`), a missed instalment (`missed_payment`),
   weekly or monthly (`weekly_not_monthly`), where to pay (`where_to_pay`), a question about one of the loan's own
   amounts ("1590 kya hai?", `what_is_amount`), then explain again simply, how long, what else
   (three things to remember, including that nobody may ask her for extra money), cash in hand, total,
   instalment (also "kitne rupaye jama / bharne / dene", "kitna jama" and the Devanagari forms, added after the
   second real call sent "kitne rupaye jama karna hai" to Gemini), then `lines.faq` (insurance incl. "bima", fee, interest, missed payment).
2. If `GOOGLE_API_KEY` is set: `gemini_answer()`. Model `gemini-3.5-flash-lite`, temperature 0, JSON output,
   `thinking_level="minimal"`, one reused client per key. The prompt carries only the loan's facts and the
   question, and asks for at most two short sentences, digits only, no advice, no invented rules, fees or dates.
   The call runs in a thread pool and is abandoned after `GEMINI_TIMEOUT_S = 3.0` (Gemini rejects request
   deadlines under 10 s, so the cut-off is ours).
3. **The fence:** the answer is discarded unless every number in both the Hindi and English text is in
   `allowed_numbers(loan)` (sanctioned, fee, insurance, deductions, cash in hand, instalment, number of
   instalments, total, total minus sanctioned, APR and its rounded value, and 1, 2, 3). "I do not know" answers
   are discarded too. Digits in the Hindi answer are then written as Hindi words ("32.8" becomes "बत्तीस दशमलव आठ").
4. Otherwise `(None, "none")`: the flow notes the question for the lender.

`warm()` opens the Gemini connection in the background at session start, so the first question is not slow.
Tests never call Gemini (`tests/conftest.py` removes the key).

## 7. `app/lines.py`, `app/numwords.py`, `app/config.py`

`L(hi, en)` returns `{"hi", "en"}`. Lines are functions of the `Loan`, so another KFS changes the words, not the
code. Hindi amounts are words (`hindi_words(48410)` is "अड़तालीस हज़ार चार सौ दस"); English uses "Rs 48,410".
`intro(recording=False)` says "This conversation is only to check this loan, and the lender keeps it. Saying no costs you
nothing, and you can say 'stop' at any time." (not "this conversation is private": the audio goes to speech services
and the lender); with `recording=True` it says instead "With your permission, this conversation is being recorded for
a demo; you can stop it at any time." (and the Hindi equivalent). Contents: `intro`, `explain`, `faq`, `noted_for_lender`, `move_on`, `ask_more`, `teachback`, `PROBE`, `RECHECK`,
`repair`, `praise`, `unclear`, `FACT_LABEL`, `private_check`, `private_yes`, `private_no`, `consent`, `sealed`,
`declined`, `not_started`, `didnt_catch`, and from the hardening pass: `well_done` (four rotating phrases),
`almost`, `once_more`, `no_pressure`, `i_hear_you`, `good_question`, `teachback_again`, `one_by_one`, `no_gifts`,
`threat_is_wrong`, `deferred`, `free_to_say_no`, `not_sure_yet`, `own_words_consent`, `own_words_answer`,
`coached_exit`, `unclear_exit`, `call_later`, `affordability_heard`, `affordability_hold`, `alone_check`,
`private_later`, `report_heard`, `private_explain`, `recap`, `sure_again`, `missed_payment`, `weekly_not_monthly`,
`where_to_pay`, `better_loan`, `longer_plan` (RBI 2022: a schedule that suits her income, no prepayment penalty),
`how_total_is_made`, `what_is_amount` (what any of the loan's amounts is), `consent_again`, `still_there` (the phone
nudge, per state), `stopped_for_callback`, `numbers_in_english_ok`, `ask_to_start_again`.

`load_settings()` reads (all optional): `SARVAM_API_KEY`, `GOOGLE_API_KEY`, `TWILIO_ACCOUNT_SID`,
`TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`, `PUBLIC_BASE_URL`, `JUDGE_TOKEN`, `CALLS_ENABLED` ("1", "true" or
"yes"). `app/phone.py` also reads `MY_PHONE_NUMBER` and `SUPERVISOR_PHONE_NUMBER` (owner numbers for limits).

`GET /api/status` returns `{voice, extract, phone, text, replay}`, each `{"ready", "reason"}`:

| Feature | Ready when | Reason when not ready |
|---|---|---|
| voice | `SARVAM_API_KEY` set | "SARVAM_API_KEY not set" |
| extract | `GOOGLE_API_KEY` set | "GOOGLE_API_KEY not set: unexpected questions are noted for the lender" (grading is rules-only either way; the key enables Gemini answers to questions) |
| phone | Sarvam key, the three Twilio values, `PUBLIC_BASE_URL` and `CALLS_ENABLED` | "Phone calls are off here: each call costs money and needs Twilio keys (see the README)" |
| text | always | |
| replay | `recording.has_replays()`: a `replays/*/manifest.json` exists (`SAMJHO_REPLAY_DIR` overrides the folder); none in the repository | "No public replay: our testers' calls stay private" |

## 8. `app/record.py` and the record

### Ledger
`Ledger.append(kind, **data)` adds `{"seq": n, "t": unix time rounded to ms, "kind": kind, ...data}` and its hash.

| kind | Fields |
|---|---|
| `session_start` | `loan_id`, `lang`, `recording` |
| `said` | `hi`, `en` |
| `heard` | `text`, `state`, `target` |
| `answered` | `question`, `source` (`fixed` or `gemini`) |
| `question_for_lender` | `text` |
| `verdict` | `fact`, `status`, `said` (int for whole amounts), `quote`, `reason` |
| `case` | `case` (`CALLBACK`, `HOLD_REVIEW` or `AFFORDABILITY_REVIEW`), `detail` |
| `consent` | `value` (`given`, `declined`, `deferred` or `not_given`), `words` |
| `early_teachback`, `one_by_one`, `numbers_in_english` | |
| `coached` | `words`, and `state` when it happened at the teach-back or check |
| `consent_rechecked`, `listening_not_consent` | `words` |
| `private_skipped` | `reason` |
| `nudged` | `state` |
| `abandoned` | `reason`, `state` |
| `summary` | every field of `Session.summary()` |
| `session_end` | |

### Hash chain
```
canon(entry) = json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
h[0]         = "0" * 64
h[i]         = sha256_hex( h[i-1] + canon(entry[i]) )   encoded as UTF-8
seal         = h[last]
```
Changing, reordering, inserting or removing any entry changes every later hash, so the seal no longer matches.
JavaScript drops the trailing `.0` from whole numbers in a download. Before hashing, the ledger stores whole
rupee amounts as integers and adds 1 ms when a timestamp rounds to a whole second. Sequence numbers preserve
order when two events share a timestamp. Verification still hashes the stored entries exactly as received.

### Record (`Session.record()`)
```json
{
  "session_id": "12 hex chars",
  "loan_id": "SAMPLE-JLG-50000",
  "language": "hi",
  "facts": {"cash_in_hand": {"status": "green", "said": 48410, "her_words": "...", "explained_again": 1}},
  "understood_all": true,
  "right_first_answer": 2,
  "right_after_samjho": 5,
  "first_answer": {"cash_in_hand": "red", "deductions": "green", "...": "..."},
  "extra_money_reported": false,
  "questions_for_lender": [],
  "consent": "given",
  "entries": ["... ledger entries ..."],
  "seal_sha256": "64 hex chars"
}
```
`facts` and `first_answer` have all five keys; `first_answer` is the status of her first answer about each fact
(`green`, `amber`, `red`, `grey`) or `"not asked"`. `right_first_answer` counts facts green on her first answer;
`right_after_samjho` counts facts green at the end. `extra_money_reported` is `true` once a demand is reported at
any point, `false` on a clear no to the private question, and `null` if the private question was never reached or
was skipped because she was not alone. `consent` is `given`, `declined`, `deferred`, `not_given`, `not_started`,
`later`, `stopped`, `incomplete` or `null`. Every ending is sealed, but only `given` is consent to the loan.

At the end the session appends a `summary` entry (every summary field: facts, both scores, extra money, questions,
consent) before `session_end`, so the score is inside the chain. `verify_record(record)` checks the chain and then that
the summary on top of the record equals that sealed copy; `scripts/verify_record.py` uses it. Changing the score on top
prints TAMPERED; changing the sealed copy breaks the chain.

### How to verify
```
python scripts/verify_record.py samjho-record-<id>.json     # prints VALID or TAMPERED and the seal
```
or `app.record.verify(record["entries"], record["seal_sha256"])`, or recompute the chain above in any language.

## 9. Event protocol (server to UI)

Typing mode returns events as JSON arrays from the REST API. Browser voice sends them as JSON text on
`/ws/browser`, between binary audio messages. A phone call publishes them to the watch hub, and the browser that
placed the call receives them on `/ws/watch`. A replay feeds the saved events (section 13) back in. The UI handles
all of them in `handleEvent()` (`web/app.js`).

| type | Fields | Producer | UI handling |
|---|---|---|---|
| `say` | `text` (session language), `hi`, `en` | `Session._say` | Bot bubble; English gloss under Hindi |
| `heard` | `text` | `Session.hear` | User bubble |
| `state` | `state` | `Session._state` | Not rendered (voice uses state for turn timing on the server) |
| `fact` | `fact`, `status` (`green`, `amber`, `red`, `grey`, `unclear`), `said`, `quote`, `reason`, `round` | `Session._fact` | Colours the fact chip, shows her words |
| `case` | `case` (`CALLBACK`, `HOLD_REVIEW`, `AFFORDABILITY_REVIEW`), `detail` | `Session._case` | Note in the case list |
| `case` | `case` (`KEY_NOT_SET`, `BUSY`, `WATCH_UNKNOWN`), `detail`; the socket then closes | `app/main.py`, `app/voice.py` | Note showing the detail |
| `record` | `record` (section 8) | `Session._finish` | Record card, JSON download |
| `latency` | `turn`, `ms` (end of her speech to first reply audio) | `app/voice.py`, from Pipecat's `UserBotLatencyObserver` | Note per turn |
| `call` | `status` (`ringing` with `to` masked, `connected`, `ended` (also after End call), `not_answered`) | `app/phone.py` | Call card in `web/phone.js` |
| `clear` | none (browser wire message) | `BrowserSerializer` after an interruption | `web/voice.js` drops queued audio |

## 10. Endpoints (`app/main.py`)

| Method and path | Request | Response |
|---|---|---|
| `GET /healthz` | | `{"ok": true}` |
| `GET /api/status` | | Section 7 |
| `POST /api/text/start` | `{"lang": "hi" or "en"}` | `{"session_id", "events"}` |
| `POST /api/text/say` | `{"session_id", "text"}`; text truncated to 500 characters | `{"events", "done"}`; 404 "session expired, start again" |
| `WS /ws/browser?lang=hi` (or `en`), `&record=1` only with the replay consent box ticked | Binary PCM16 mono 16 kHz audio | Binary PCM16 16 kHz reply audio; JSON events. No Sarvam key: `KEY_NOT_SET`, close. More than 4 live sessions: `BUSY`, close |
| `POST /api/call` | `{"phone": "+91...", "consent": true, "lang", "k", "record": false}` | `{"ok", "watch_id", "call_id" (masked), "to" (masked)}`. Errors: 403 paused (`CALLS_ENABLED` off) or wrong access code; 503 keys not set; 400 no consent or not an Indian mobile; 429 limit reached; 502 Twilio refused |
| `POST /api/call/end` | `{"watch_id"}` (only the page that placed the call holds it) | `{"ok": true}` after Twilio ends the call; 404 "No such call, or it has already ended." |
| `WS /ws/twilio` | Twilio Media Stream (8 kHz mulaw) carrying the one-time token `t` | Runs the phone session; closes with 1008 on a bad handshake or an unknown, used, expired or mismatched token |
| `WS /ws/watch?id=<watch_id>` | | The call's events (backlog first, then live), then close. Unknown id: `WATCH_UNKNOWN`, close |
| `GET /api/replays` | | Manifests of saved replays, newest first (`recording.list_replays()`); `[]` if none |
| `GET /api/replays/{rid}/events` | | The replay's events, each with `t`; 404 "no such replay" for an unknown or unsafe id |
| `GET /api/replays/{rid}/audio` | | `audio.wav` as `audio/wav`; 404 "no audio for this replay" |
| `GET /`, `GET /static/*` | | `web/index.html`, files in `web/` |

Typing sessions: in-memory, 30-minute idle expiry (`SESSION_TTL`), at most 200 (`MAX_SESSIONS`). FastAPI's
`/docs` and `/redoc` are disabled.

## 11. Voice pipeline: `app/voice.py`, `app/browser_serializer.py`

`build_worker(websocket, session, profile, serializer, api_key, publish=None, session_timeout=SESSION_TIMEOUT_SECS,
recorder=None)` builds: `transport.input`, `EchoGate`, `SarvamSTTService`, user turn aggregator, `Brain`,
`SarvamTTSService`, `transport.output`, with `UserBotLatencyObserver` for `latency` events. With a `Recorder`, a
Pipecat `AudioBufferProcessor` (mono, the profile's rate, `auto_start_recording=True`) is added after
`transport.output`, so it hears her audio as it came in and Samjho's as it was sent; `on_recording_started` calls
`recorder.restart_clock()` and `on_audio_data` passes the PCM to `recorder.add_audio()`.

| Item | Browser profile (`BROWSER`) | Phone profile (`PHONE`) |
|---|---|---|
| Entry | `run_browser_session(websocket, lang, api_key, record=False)`; at most 4 at once (`MAX_SESSIONS`) | `run_phone_session(..., time_limit, record=False)` from `CallDesk.run_stream`; concurrency bounded by `app/limits.py` (2 calls) |
| Rate and serializer | 16 kHz, `BrowserSerializer` | 8 kHz, Pipecat `TwilioFrameSerializer` with `auto_hang_up=True` |
| Speech-to-text | Sarvam `saaras:v4`, `codemix`, key-term hints (hazaar, kisht, bima, hafta, EMI and Devanagari forms) | same |
| Text-to-speech | Sarvam `bulbul:v4-flash`, voices `kavya_hi_conversational` (Hindi), `ishita_en_customer` (English) | same |
| Turn end | Silero VAD (confidence 0.7, start 0.2 s, stop 0.2 s); `StateSpeechTimeout`: 0.9 s when a number is expected, 0.6 s in `consent`, `alone`, `private`, `final_consent` (`YES_NO_STATES`) | same |
| Interruptions | None: `EchoGate` blanks mic audio while the bot speaks plus 0.25 s; `AlwaysUserMuteStrategy` | Allowed: `QuietVADStart` starts a turn on voice only while the bot is silent; while it speaks, `MinWordsUserTurnStartStrategy(min_words=2)` |
| Amount read-outs | (already half duplex) | `CriticalReadoutMute` mutes, and `EchoGate(only_if=brain.critical)` blanks audio before speech-to-text, while a reply containing an amount (digits, "रुपये", "Rs") plays |
| Events | Down the pipeline as JSON on the same socket | `publish` to the watch hub, never to Twilio |
| Time limit | 480 s session timeout (`SESSION_TIMEOUT_SECS`) | Twilio `time_limit=480` (`CALL_TIME_LIMIT`), pipeline timeout 510 s. Raised from 300 s after the first real call hit the limit before consent |
| Silence | No nudge (`Brain(idle_secs=None)` for the half-duplex profile); the open mic simply waits | `Brain(idle_secs=IDLE_NUDGE_SECS)`: 12 s after Samjho stops with no voice activity, `Session.nudge()` says `lines.still_there(state)` (what this step needs: yes or no, a question or "next", her own words) and logs a `nudged` ledger entry; at most `MAX_NUDGES = 2` in a row, reset by her next turn. Added after a soft "next" on a real call never reached the speech detector |
| Recording | `Recorder(session, "browser")` when `record` | `Recorder(session, "phone")` when `Pending.record` |

`Brain`: on start, emits `Session.start()` events; on each final user turn, runs `Session.hear(text)` in a worker
thread; sends every event; speaks all `say` lines of one reply as one utterance (so the user is not unmuted
between lines); ends the pipeline after the goodbye. No LLM is called. With a recorder, `Brain.send_event()` also
passes every event to `recorder.event()`; in the browser the `latency` event, sent as an urgent frame, is
recorded separately. `Brain.last_turn_at` is the monotonic time of the last final user turn. `Session.hear()` runs
shielded: when her next words interrupt a turn, its reply is kept and spoken with the next one, never only logged.
When the client disconnects or the session times out, `Brain.abandon(reason)` seals the session through
`Session.abandon()` (consent `incomplete`, CALLBACK) before the pipeline is cancelled.

`plausible_latency(seconds, last_turn_at, now)`: False when no turn has arrived yet, or when the reading is longer
than the time since that turn plus `_TURN_RELEASE_MAX_SECS = 3.0` (speech timeout plus the last transcript). Such
a reading timed a sound she made earlier (on the first real call, "hello" during the greeting gave 16.4 s for a
reply that took about 1.3 s); it is logged as dropped and no `latency` event is sent.

`save_recording(recorder)` runs `recorder.save()` in a thread after the pipeline ends (in a `finally`, so also on
disconnect or timeout); an error is logged and does not affect the session.

`BrowserSerializer`: in, binary PCM16 mono 16 kHz (text messages ignored); out, binary PCM16 16 kHz audio, JSON
text for events, `{"type": "clear"}` after an interruption.

Browser client (`web/voice.js`, `web/mic-worklet.js`): AudioWorklet downsamples the mic to 16 kHz PCM16 in
20 ms chunks; playback is gapless with a 0.12 s cushion; the mic sends silence while playing and for 0.3 s after.

## 12. Phone: `app/phone.py` and `app/limits.py` (proven on 15 real calls)

`CallDesk.place(number, consent, lang, k, ip, record=False)` checks, in order: `CALLS_ENABLED`; Sarvam, Twilio and
`PUBLIC_BASE_URL` set; `JUDGE_TOKEN` matches `k` if set (constant-time); consent ticked; number matches
`^\+91[6-9]\d{9}$`; `CallLimiter.reserve()`. Then it creates a one-time token (`secrets.token_urlsafe(24)`) and a
watch id, keeps a `Pending` (watch id, language, limit reservation, masked number, time, and `record`), opens the watch channel, and calls
Twilio `calls.create(to, from_, twiml, time_limit=480, timeout=30)` (`CALL_TIME_LIMIT = 480`, `RING_TIMEOUT = 30`)
with TwiML `<Connect><Stream url="wss://HOST/ws/twilio"><Parameter name="t" .../>`. If the stream has not
connected after `TOKEN_TTL = 120` s, the slot is released and the watcher told "not answered". Refusals for the
kill switch and the access code end with `still_works()`: "Typing and replay still work." once a replay exists,
else "Typing still works."

`run_stream(websocket)`: `parse_telephony_websocket`, then `claim(token, call_sid)`: one use, within 120 s, and
for the call SID it was issued to. Holds the limit slot for the call, runs `run_phone_session` (with
`record=pending.record`), releases the slot
and closes the watch channel at the end.

`hang_up(watch_id)`: the watch id is the permission (only the page that placed the call was given it). It looks up
the call SID kept at `place()`, asks Twilio to set the call to `completed`, publishes `call` `ended` and returns
True; an unknown watch id or a Twilio error returns False, which `POST /api/call/end` turns into 404.

`WatchHub`: in-process pub/sub per watch id; keeps up to 500 events for late watchers; channels expire after an
hour.

`client_ip(request)`: the socket address; `CF-Connecting-IP` or `X-Forwarded-For` only when the request comes
from loopback (a local tunnel).

`CallLimiter` tracks rolling windows in memory using a salted HMAC of each number. The call desk reads
`limits_from_env()` once when first used. A restart picks up changes and clears counters.
An invalid setting logs its name and falls back to its own default.

| Limit | Env name | Default | Inclusive range |
|---|---|---:|---|
| Seconds between calls to a number | `LIMIT_NUMBER_COOLDOWN_SECS` | 1800 | 60 to 86400 |
| Calls per number in 24 h | `LIMIT_NUMBER_PER_DAY` | 3 | 1 to 20 |
| Calls per IP in 1 h | `LIMIT_IP_PER_HOUR` | 3 | 1 to 100 |
| Calls overall in 24 h | `LIMIT_GLOBAL_PER_DAY` | 40 | 1 to 200 |

Two calls can run at once. Ringing holds a slot for 90 seconds. Owner numbers skip the per-number and
per-IP checks and still count toward global limits.

Logs show numbers masked (`+91XXXXXX1234`) and call SIDs shortened.

## 13. Recording and replay: `app/recording.py`, `web/replay.js`

Only for a browser or phone session started with the consent box ticked (`CONSENT_TEXT`, the same words as the box
in `web/index.html`). The screen shows "Recording for a demo replay" (`web/voice.js`, `web/phone.js`).

`Recorder(session, channel, clock=time.monotonic)`:
- `event(ev)`: keeps `{"t": seconds since _t0 (3 decimals, never negative), **mask_numbers(ev)}`.
- `restart_clock()`: sets `_t0` again when the audio recording starts, so event times line up with the audio.
- `add_audio(pcm, rate)`: appends PCM16 mono and keeps the rate.
- `save(root=None) -> Path | None`: nothing is saved if no `heard` event was kept. Otherwise writes
  `<root>/<UTC date>_<session id>/` with `events.jsonl` (one JSON event per line), `audio.wav` (mono, 16-bit, the
  profile's rate: 16 kHz browser, 8 kHz phone) when audio was captured, and `manifest.json`.

`manifest.json`: `id`, `session_id`, `lang`, `channel` (`browser` or `phone`), `started_at` (UTC, seconds),
`duration_s` (the longer of the last event time and the audio length), `consent_text`, `spoken_consent`,
`right_first_answer`, `right_after_samjho`, `seal_sha256` (all from `Session.record()`), `has_audio`.

`mask_numbers(value)`: in any nested string, dict or list, replaces anything matching `_PHONE` (Indian mobiles with
or without `+91` or `0`, spaces or dashes) with `XXXXXX` plus the last four digits. Digits touching ASCII letters
are part of a hash or an id and are left alone, so the seal is never altered.

Reading: `replay_dir()` is `SAMJHO_REPLAY_DIR` if set, else `replays/` (`DEFAULT_DIR`). `list_replays()` reads every
`*/manifest.json`, sets `id` to the folder name, skips unreadable ones, newest `started_at` first. `has_replays()`
gates the tile. `replay_file(rid, name)` returns a path only if `rid` matches `REPLAY_ID` (`^[A-Za-z0-9_-]{1,80}$`),
`name` is `events.jsonl`, `audio.wav` or `manifest.json`, the resolved path's grandparent is the replay folder and
the file exists; else `None`. `read_events(rid)` parses `events.jsonl` through `replay_file`.

`web/replay.js` (`window.samjhoReplay = {open, stop}`): `open()` fetches `/api/replays`; with one replay it plays it,
with several it shows a picker labelled by date, channel, language, length and score. `play(m)` resets the panel,
fetches the events, shows the badge "REPLAY of a real consented session, recorded <date>. Not live.", plays the
audio (if blocked from autoplay, the person presses play), and every 50 ms dispatches to `window.samjhoHandleEvent`
each event whose `t` the audio has passed (wall clock when there is no audio). Seeking resets the panel and replays
the events up to the new time. Clicking any other tile stops the replay first, so its events never mix into a live
panel.

`scripts/voice_smoke.py --record` sets `SAMJHO_REPLAY_DIR` to `scratch/replays` (synthetic voices never go in
`replays/`) and checks the saved replay: events in time order, all `heard` turns present, audio length matching the
events and the manifest, and the manifest keys.

## 14. Evaluation and scripts

`eval/run_eval.py`: each line of an `eval/*.jsonl` file is `{"text", "target", "expect": {fact: status},
"source"}`. It grades every line and reports phrases, checks, accuracy, false passes (green when the expected
status is not green) and false fails; exits 1 on any false pass. `eval/synthetic.jsonl`: 53 phrases written by us
in Hindi, Devanagari, Hinglish, English and digits. Current result: 71 of 71 checks right, 0 false passes. Field
phrases from consented sessions go in a separate file with `"source": "field"` (Planned, step 7).

Run: `python -m eval.run_eval`.

Scripts (need keys; not in CI): `scripts/verify_record.py` (seal check); `scripts/voice_smoke.py` (plays
Sarvam-made Hindi answers into a local server over a real WebSocket, prints per-turn latency);
`scripts/call_smoke.py` (live call to `MY_PHONE_NUMBER`, or `--simulate`: the real `/api/call`, TwiML,
`/ws/twilio` and `/ws/watch` with live Sarvam speech, faking only Twilio's dialler and the handset).

## 15. Test map (1139 tests)

| File | Count | Covers |
|---|---|---|
| `tests/test_hi_numbers.py` | 544 | Every word 0 to 99 in both scripts; spelling variants; composition; separating adjacent numbers; fail closed; confusion flags; spans; code-mixed sentences; frequency, count, duration; `normalize`; round trip with `app/numwords.py`; no em dashes |
| `tests/test_flow.py` | 364 | Yes/no (12 cases); classic miss red; correct teach-back all green; bare number answers the asked fact; one deduction amber; "52 hafte" not rupees; "aur" splits clauses; schedule quoted in her words; happy path seals a verifiable record; repair quotes her words and rechecks; two failed rounds give UNCLEAR and CALLBACK; HOLD_REVIEW; FAQ answer; unknown question noted for the lender; "no" at the start; English mode; tampering breaks the seal; integer amounts so a browser copy verifies; first-answer and after-Samjho counts; real questions get real answers (6 cases from the first real-mic test); move on after five questions; Gemini answers may only use the loan's numbers; a recorded session says so aloud first; from the two real calls: an amount cut at a pause read as one, a comma is a list, a small number before a round one not joined, one number answers the question despite a loose word, a fact handed to a callback not graded or announced again, the loan amount said first does not block her cash-in-hand answer, a cued wrong amount still counts, "how much to deposit" gets the fixed instalment answer; from the 29 and 30 Nov real calls and the hardening pass, each from the exact words: consent rules (listening cues, negated, deferred, coached, tired, conditional and unaffordable yeses, polite "na", "no no, I agree"), stop requests aimed only at Samjho, the alone check and the private question, demands and worries about paying heard anywhere, self-corrections, negated and echoed numbers and someone else's answer not graded, numbers in English, say it again, questions at the check, teach-back and final consent, colloquial and Indian-English amounts, the recap, the tighter bands |
| `tests/test_phone.py` | 59 | Number rule and masking; TwiML; bounded environment settings, fourth booth call with a fake dialler, per-number, per-IP, concurrency, daily and owner limits, salted hashes; refusal without keys; kill switch per request; access code; consent; call placed with limits and watch id; Twilio error releases the slot; 429; token claimed once, for its own call, and expiry; bad token rejected; watch hub backlog and live events; `/ws/watch`; `Brain` publishes to the hub and flags amount replies; read-out mute and quiet VAD start; phone pipeline builds offline at 8 kHz; refusals offer replay only when one exists; the page that placed a call can end it and an unknown watch id cannot; the phone nudges after silence at most twice (the browser never); a dropped line publishes a sealed incomplete record; a reply cancelled by her next words is spoken with the next one |
| `tests/test_voice.py` | 7 | Serializer in and out; `/ws/browser` refuses politely without a key; turn timeout follows the session state; `Brain` speaks one utterance per reply and ends when done; a latency reading older than the turn is dropped |
| `tests/test_replay.py` | 30 | Phone numbers masked in many formats, amounts, ids and hashes not masked, masking reaches nested record entries; event times from the start and restarted with the audio; save writes events, audio and manifest; nothing saved when she never spoke; the status gate needs a manifest; listing, events and audio over the API; unknown and unsafe ids rejected; `replay_file` is path safe; `Brain` records every event it sends; a phone call carries the recording choice |
| `tests/test_app.py` | 7 | No-keys start and main screen; status names missing keys; status never echoes a key |
| `tests/test_offscript.py` | 29 | Questions, alternatives, pauses, spoken digits, split amounts, contextual schedule and subtraction |
| `tests/test_stage.py` | 13 | Offline assets, examples, verification, hang-up, protected demo number |
| `tests/test_lender.py` | 29 | Both scripts, record isolation, access, bounded storage, safe summaries, filtering and print controls |
| `tests/test_loans.py` | 54 | Input checks, first-sample wording, amounts in both languages, seal, API, queue privacy and fake dialler |
| `tests/test_eval.py` | 1 | At least 50 phrases, 0 false passes, accuracy at least 95% |
| `tests/test_source_hygiene.py` | 2 | No control characters and no em dashes in `app/`, `web/`, `tests/`, `docs/` |
| `tests/conftest.py` | | Clears local provider and call settings for each test |
| `.github/workflows/ci.yml` | | `pytest` on every push and pull request; fresh-clone `docker compose up` with no keys |
| Planned | | Field phrases in the eval (step 7). Real calls are run by hand with `scripts/call_smoke.py`, not in CI |

Run: `python -m pytest -q`.

## Projector API

- `GET /stage` serves the local conversation view. `GET /api/example/{name}` runs a fixed, labelled synthetic
  conversation without warming Gemini. The response contains event batches for each turn.
- `POST /api/text/end` and typed replies share a per-session lock. Ending an unfinished session produces an
  incomplete record with a callback. A second end returns no events.
- `POST /api/verify` checks a JSON record and returns a boolean `valid` field. Requests over 500,000 bytes get 413.
- The `demo` phone alias requires consent, a configured judge token, the correct access code and a valid supervisor
  number. Status supplies the masked destination only when configured. All ordinary limits still apply.
- A fact event supplies `expected` after an answer and `tolerance` for amounts. The screen keeps the original
  record unchanged during edits. The microphone and phone modes on this page never request recording.

## Review queue

- The single worker runs nine synthetic sessions at startup. A missing seed file leaves the service available.
  Guided examples never create live rows. The matching seed has a separate session ID and seal.
- At finish or disconnect, Session queues the caller's record first. The queue takes an independent copy.
  A locked deque retains the newest 500 records, including examples, until restart. Its source, channel,
  browser scope and masked number live outside the sealed fields. Queue failure cannot undo a sealed answer.
- `GET /api/records` accepts a case flag and a limit from 1 to 500 (default 100). Counts cover the visible
  records before filtering. `POST /api/records/{session_id}/verify` rechecks the server copy. Either route
  needs the matching `X-Samjho-Key` when a judge token is set. Without a configured token, live rows are scoped
  to the browser's HTTP-only, same-site cookie. An unknown or out-of-scope verification returns 404.
- `/lender` polls every 1.5 seconds and prints just the selected summary. Clear requires agreement, five
  understood facts, no open questions and no flags. Cases use fixed descriptions. There is no routing or timer.
