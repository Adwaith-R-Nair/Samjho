# Build log

How Samjho was built during Round 2 and the finale of the Scaler x Wispr Flow "India Runs on Voice" hackathon,
in order, including what was decided, what was built, what broke, and how each problem was handled. Updated in the
same commit as each feature or fix. Times are IST. Everything here happened; nothing is reconstructed or staged.

[Current walkthrough](EXPLAINED.md) · [Architecture](ARCHITECTURE.md) · [Reproduce the checks](TESTING.md) · [Bug register](../bugs.md) · [Latest changes](#13-december-2026--explaining-the-cost-of-borrowing)

## Ground rules for the build
- Round 2 code was written during its build window. The finale permits pre-event changes. The Round 1 idea and research existed before 27 Nov; no code did.
- Built by voice: Adwaith dictates instructions to Claude Code with Wispr Flow (see FLOW_LOG.md).
- Synthetic loans and people only. Real test sessions only with spoken consent; results reported as they happened.
- Every number Samjho judges is checked in code. An LLM may help find fields in speech; it never decides right or wrong.

## 27 Nov: reading the brief and choosing what to build
**Rules captured.** The Round 2 dashboard did not give one problem statement. It asked for "something people in
India do today by typing, tapping or filling forms", made to work by voice, under one of five themes, extending
the Round 1 idea or starting a new one. Deliverables: public GitHub that starts with docker compose and no keys,
code written in the window (300+ lines), a 3-minute YouTube demo, a pitch deck PDF read as text, and an optional
live link tested by the organisers until 2 Dec.

**Blocker: is a loan explainer a "doing" task?** Three independent first reviews (a Claude strategist, ChatGPT,
Gemini) split. Two preferred new ideas (a garage job card by voice; a supplier order by voice) because Samjho
could read as "understanding" rather than doing, and its user tests would be role-play.

**How it was resolved.** A head-to-head between "Samjho, reframed" and "Bolo Job Card" with an advocate and a
prosecutor agent for each, plus fresh and continued ChatGPT and Gemini chats, then a no-context Claude panel and
a full-context adjudicator. The first model votes went 3 to 1 for the job card. Then the research agents found
facts the models had not seen:
- Against the job card: a product already sells spoken job details into garage invoices in 10 Indian languages;
  WhatsApp approval links for extra work already exist; Hindi is the mother tongue of only about 6% of Bengaluru;
  calls from a US number now show as "International Call" on Indian phones.
- For Samjho: an RBI Deputy Governor said on 13 Nov 2026 that "pseudo consent is a mere compliance formality";
  a March 2026 Sa-Dhan survey of 1,264 borrowers found 91% call pricing "very clear" while 72% say they paid no
  processing fee, though most are charged one; the acknowledgement today is literally a form step (thumbprint,
  OTP or an "I agree" tap).
With those facts every reviewer, in every chat, picked Samjho. Decision: extend Round 1 as "Her voice, not her
thumb", built in Hindi with an English mode for judges.

**Honest limits recorded at decision time.** Vendors already read loan terms aloud and record a "yes" (including
our speech provider's own loan agents), and a small public hackathon project already tries Hindi teach-back with
an LLM grader. Samjho never claims to be first at teach-back. What it does differently: she says the loan back in
her own words, every number is checked in code, only what she got wrong is explained again with her own figures,
and an extra-money question goes privately to the grievance officer.

## 27 to 28 Nov: accounts and hosting
- Sarvam (speech) and Gemini keys created and tested: a Hindi line was synthesised and the Flash models listed.
- Twilio: a paid account is needed because trial accounts cannot call India. Upgrade waits on an international-
  enabled card (UPI is not accepted). Phone calls are scheduled after browser voice, so this does not block work.
- Hosting blocker: Azure for Students would not verify the college account (sign-in found no account; creating
  one rejected a college address; the verification link returned "The client does not have access rights to the
  content"). Switched to a Railway trial ($5 one-time, no card) for the live link. A laptop Cloudflare tunnel is
  used for development only, because a laptop cannot be trusted to stay up through judging.

## 28 Nov: the build
### Commit 1: the app starts with no keys
FastAPI serves one screen with the four ways to start (browser voice, real call, typing, replay) and the panel of
five facts. `/api/status` names the missing key for each feature and never returns a key's value. docker compose
starts it with no `.env`; a CI job does exactly that from a fresh clone and checks the screen and the "not set"
message. Three tests.

### Commit 2: docs, build log and Flow log
This file and FLOW_LOG.md.

### Commit 3: reading numbers from Hindi, Hinglish and English speech
`app/hi_numbers.py`, built by a parallel agent against a fixed interface, with 544 table-driven tests: every
number 0 to 99 in both scripts with spelling variants, compositions ("adtaalis hazaar chaar sau das" is 48,410),
dedh, dhai, saade, sava and paune, English words, digits in any grouping, and separation of adjacent numbers.
Words that phone audio often swaps (pachaas and pachpan, sattar and satrah, fifteen and fifty) come back flagged
with the other reading. Known limits are listed in the module docstring (for example "aur" never joins numbers).

### Commit 4: the conversation, the five checks and the sealed record, in typing mode
`app/flow.py` runs consent, explanation with questions, teach-back, ask-repair-recheck for each fact that is not
right (two rounds, then a human callback, never a block), the private extra-money question and spoken consent.
`app/grade.py` assigns each number to a fact from the words around it and judges it in code against
`app/loan.py`. `app/record.py` chains every entry with SHA-256; the seal is the last hash. The UI shows the
conversation with English subtitles, turns each fact chip green, amber or red with her own words, and offers the
sealed record as a download.

Bugs found and fixed before this commit (all now covered by tests):
1. **Unclear words turned right answers amber.** Once the parser flagged "pachaas" (could be pachpan), the grader
   made every flagged number amber, so a correct teach-back never went fully green and the classic miss of
   Rs 50,000 showed amber, not red. Fix: a flagged word only matters if the other reading would change the
   verdict; 50,000 and 55,000 are both wrong, so it is red.
2. **Numbers matched to the wrong fact.** In "har hafte 1095 dena hai, kul 56,940", the word "kul" (total) was
   the nearest cue to 1095, so the instalment was judged as a total. Fix: cue words only count inside the same
   clause (split on commas, "aur", "phir", danda), and "har hafte", "dena" and "bharne" now mark an instalment.
3. **A scripted edit wrote a backspace byte instead of the regex `\b`.** Clause splitting on "aur" silently did
   nothing while tests still passed. Found by printing the compiled pattern. Fix, plus a new test that fails if
   any source file contains a control character (and one for em dashes).
4. **The question "bima kyun lagta hai?" got no answer.** The pattern was `bee?ma` and missed "bima". Fixed.
5. **A downloaded record would not verify.** Amounts were stored as floats (48410.0); a browser re-writing the
   JSON prints 48410, which changes the hash. Found by the docs agent while writing the LLD. Fix: whole amounts are
   stored as integers; a test re-serialises the record and checks the seal.
6. **The replay tile was clickable with nothing behind it.** Replay now reports "not ready" until a consented
   real session is added under `replays/`.

### Commit 5: design docs, a browser run-through, and a before/after score
PRD, roadmap, high-level and low-level design written by a docs agent from the code, every claim checked against
it; anything not built is marked Planned. The agent also found bugs 5 and 6 above.

A full typed session in Chrome (Hindi mode) went: classic miss caught red, re-explained with her words, four
facts repaired, extra-money report held for the grievance officer, consent sealed. It surfaced three UI bugs, all
fixed here: the answer box showed before a session started (a CSS `display` rule overrode `hidden`); the amber
label said "explained again" before anything was explained; and a repair quoted our label "monthly" instead of
her words "har mahine". The schedule is now quoted in her words (`_freq_quote`, tested on "mahine nahi, har hafte").

New: each record counts what she got right on her first answer and what she got right after Samjho (in that run:
2 of 5, then 5 of 5). This is the per-session result the video and deck will report from real test sessions.

### Commit 6: an evaluation harness that counts false passes
`eval/run_eval.py` grades a fixed set of answers and reports accuracy and, above all, false passes (a fact
marked understood when it was not). `eval/synthetic.jsonl` holds 53 answers we wrote (teach-backs and direct
answers in Hindi, Devanagari, Hinglish, English and digits, right and wrong). First run: 69 of 71 checks right,
0 false passes. Both misses were our expectations, not the grader: for the total, "pachaas hazaar" could be
"pachpan hazaar" (55,000, which is only close), so the two readings give different verdicts and Samjho correctly
asks again instead of marking it wrong. After correcting those two: 71 of 71. A test fails the build on any false
pass. Honest limit: a set we wrote ourselves says little about real speech; phrases heard in consented field
sessions go into a separate `field` file with their source marked.

### Commit 7: talking to Samjho in the browser
"Talk in the browser" runs the same Session by voice. The mic is captured with an AudioWorklet at 16 kHz and
sent over one WebSocket (`/ws/browser`); Pipecat 1.17 runs Sarvam saaras:v4 speech-to-text in codemix mode,
Silero voice activity detection, a turn end that waits 0.9 s when a number is expected and 0.6 s for yes or no,
then our Brain processor (no LLM: it calls `Session.hear()`), then Sarvam bulbul:v4-flash speech in a Hindi or
English (India) female voice. Every event goes to the UI as JSON on the same socket. Built by a parallel agent
that checked each Pipecat class against the installed source, because names changed in 1.17.

Measured, not estimated: a live script (`scripts/voice_smoke.py`) plays Sarvam-made Hindi answers into a local
server over a real WebSocket. The wrong teach-back "50,000 हाथ में आएंगे" came back red. End of speech to first
reply audio was about 1.05 s for yes or no turns and 1.3 to 1.37 s for number turns, of which 0.6 or 0.9 s is the
deliberate wait for her to finish.

Problems met and how they were handled:
1. **Echo.** A plain WebSocket gets no browser echo cancellation, so laptop speakers would feed Samjho's voice back
   in as the borrower. Chosen trade-off: half duplex. The browser sends silence while playing, the server blanks
   mic audio while the bot speaks plus 0.25 s, and the user is muted in that window. Cost: she cannot interrupt in
   the browser (planned for the phone, where the handset cancels echo).
2. **The user was unmuted between lines of one reply.** Each line was a separate speech request, so the bot
   "stopped speaking" between them and a stray word could cut the explanation. Fix: one utterance per reply. Cost:
   the subtitles of a reply appear together.
3. **A very short "हाँ" (0.28 s) did not trigger voice detection** in the synthetic test. To verify on a real mic.
4. **Speech-to-text writes numbers as digits ("50,000")**; the parser already handled that.
5. Notices such as "SARVAM_API_KEY not set" and "too many live sessions" showed only their code in the panel.
   Fixed to show the explanation.

### Commit 8: a README that only claims what runs, and a record checker
The README was rewritten for judges: what works today with the file that does it, what is planned, the numbers
we measured (0 false passes on 53 synthetic answers; about 1.05 s and 1.3 s reply times in the browser), how to
run it, and honest limits. `scripts/verify_record.py` checks a downloaded record against its seal; tried on a
real record (VALID) and on the same record with one timestamp changed by one second (TAMPERED).

### Commit 9: answering her real questions (from the first real-mic test)
Adwaith tried "Talk in the browser" with his own voice. Speech recognition and the voice worked (reply times on
screen: 1.07, 1.33, 1.58 and 1.34 s), but every question he asked got "the lender will answer this":
"एक और बार ... थोड़े और आसान भाषा में?" (explain again, simpler), "ये मुझे कब तक चुकाना होगा?" (until when?) and
"किस्त के अलावा ... कुछ कहोगी?" (what else besides the instalment?). Only four fixed questions existed (insurance,
fee, interest, missed payment), so a real borrower would have been stonewalled.

Fix, in `app/answer.py`, three layers:
1. Fixed answers for what people actually ask: explain again slowly and simply, how long, cash in hand, total,
   instalment, "what else" (three things to remember, including that nobody may ask her for extra money), plus the
   original four. His three questions are now permanent tests.
2. For anything else, Gemini, fenced: it sees only the loan's facts, and every number in its answer must be one of
   the loan's own numbers, or the answer is thrown away (tested with "Rs 200 penalty" and "4,500 a month"). It
   explains; it never judges her understanding. Questions the facts cannot answer (early repayment, first due date)
   correctly fall through to "noted for the lender".
3. After three questions Samjho says "good questions, let us move on" and goes to the teach-back, so a session
   cannot stall.

Problems met on the way:
- `gemini-2.5-flash-lite` returned 404: retired for new accounts. Switched to `gemini-3.5-flash-lite`.
- Gemini rejects request deadlines under 10 s, so the 2.5 s limit made every call fail. The cut-off is now enforced
  on our side with a thread future (3 s); a slower answer is dropped.
- Answers took 2 to 3 s. Two fixes measured live: `thinking_level="minimal"` (about 0.7 s on a short prompt) and
  reusing one client instead of a new connection per question (about 1 s once warm). The connection is opened in
  the background when a session starts. A cold first call can still take 3 s.
- Gemini once answered "मुझे नहीं पता" (I do not know) instead of an empty reply; such answers are now dropped.
- "32.8" was read as "बत्तीस.आठ"; decimals are now spoken as "बत्तीस दशमलव आठ".
- A scripted edit again broke a string (a literal newline inside a quote); found by the import error and fixed by
  hand. Scripted multi-line edits are now done with the editor instead.
- Tests never call Gemini, even with a key in `.env` (`tests/conftest.py`).

### Commit 10: the real phone call, built and proven in a simulated call
`app/phone.py`, `app/limits.py`, `web/phone.js`: "Get a real phone call" places a Twilio call to an Indian mobile
and runs the same Session on it. One pipeline builder now serves both channels (`app/voice.py`): the phone runs at
8 kHz end to end with Twilio's serializer, and because the handset cancels echo, the caller can interrupt; two or
more words are needed while Samjho speaks, so "haan" or "hmm" do not cut it off. While a reply with amounts plays,
the caller is muted so the numbers are heard in full. The browser that asked for the call watches it live over
`/ws/watch`.

Protection for a public link (`app/limits.py`): consent checkbox, Indian mobiles only, per number 1 call per 30
minutes and 3 a day (stored only as a salted hash), 3 per IP per hour, 2 at once and 40 a day overall, a
`CALLS_ENABLED` switch read on every request, an optional `JUDGE_TOKEN`, and a one-time token on the Twilio stream
so nobody else can attach to a call. Calls end after 5 minutes. Numbers appear in logs only masked.

Proof so far: no Twilio account yet, so `scripts/call_smoke.py --simulate` runs a whole call locally with live
Sarvam speech through the real `/api/call`, TwiML, `/ws/twilio` and `/ws/watch`, faking only Twilio's dialler and
the handset (8 kHz, 20 ms frames, real time). It passed: barge-in, muting during amounts, "50,000 हाथ में" caught
red, the watch panel saw every event; replies in 1.03, 1.36 and 1.34 s. 36 new tests.

Problems met:
1. Pipecat's Twilio serializer forwards UI messages to Twilio. Events now go to an in-process watch hub instead.
2. Speech muted while amounts were read sat in the speech-to-text buffer and leaked into the next turn's
   transcript. The mute flag now also silences the audio going into speech-to-text.
3. Questions that wait on Gemini could block the audio loop for up to 3 s. `Session.hear()` now runs in a thread.
4. The 4-minute call limit was shorter than a full session with repairs; raised to 5 minutes.
Not yet proven, and planned for the first real call: hang-up via Twilio's API, real network audio, the
"International Call" label, and how fast barge-in feels on a real line (about 1 s in the simulation).

### Commit 12: consented recordings that judges can replay
A tester can tick "Save this session as a demo replay. The person speaking agrees to be recorded and shown." (off by
default). The session is then saved under `replays/<date>_<id>/`: every UI event with its time, one mixed WAV of
both voices (Pipecat's AudioBufferProcessor placed after the output so it hears both), and a manifest with the
before/after score and the seal. "Replay a real test session" plays the audio and fires the events at their
recorded times, so the transcript, fact chips and record appear in sync, under a "REPLAY of a real consented
session, not live" badge. Phone numbers are masked in saved events; ids and paths are checked so nothing outside
`replays/` can be served. The tile stays off until a real replay exists; synthetic test replays go to `scratch/`.

Added after review: Samjho now says aloud at the start of a recorded session that it is being recorded, with her
permission, and that she can stop it (`lines.intro(recording=True)`), and the session log notes it.

Observed in the live test run: one turn took 4.9 s instead of about 1.3 s; the server log showed Sarvam
speech-to-text returning the transcript about 4.5 s after she stopped. Not our code, not Gemini. It will show in the
latency strip if it happens; to watch in real sessions.

Known limits: a 5-minute session is about 10 MB of WAV in git; the audio runs on for a few seconds after the last
event, until the socket closes.

### Commit 13: the first real phone call, and the four bugs it found
28 Nov, about 10:52 pm. Twilio account upgraded, Individual compliance profile approved the same day, a US local
number bought (Voice only; A2P SMS registration and SHAKEN/STIR skipped, both are for US messaging or US callees).
India was already enabled in Voice Geo Permissions. The app ran on the laptop behind a Cloudflare quick tunnel
(`cloudflared` 2026.11.2). `scripts/call_smoke.py` rang the builder's own mobile; he played a borrower in Hindi.

What worked on a real line: the call connected, Samjho was heard clearly, Sarvam transcribed phone audio well
(Hinglish like "52 weeks tak chalega" and "एक बार और बता सकते हो" came through), questions got answers, barge-in
and muting behaved, and the lender-side panel followed the call live.

Measured: reply time median **1.35 s** over 11 turns (1.32 s to 1.48 s). Sarvam speech-to-text first byte 0.28 s to
0.52 s, text-to-speech first byte 0.23 s to 0.52 s.

What broke, and the fix for each (tests use the exact transcripts):
1. "एक हज़ार पचानवे" came back from speech-to-text as **"1000. 95"**: a pause cut one amount in two, so 1,095
   was read as 1,000 and 95, judged "close, not exact", and the instalment went to a callback though he had it
   right. `grade._join_split_amounts` rejoins a round thousand (or hundred) followed, after only a full stop or a
   space, by a smaller number. A comma still separates ("1000, 95" stays two numbers).
2. Asked for the total, he said **"56,000 किस्त"**. The word "kisht" pulled the number to the instalment, so
   the total stayed unanswered. Now a single number answering a question goes to the fact asked about when it is
   closer to that fact's value than to the one the loose word points at.
3. That misassigned number re-graded the instalment, which was already handed to a callback, and Samjho
   announced the **same callback twice**. A fact closed for a callback is no longer re-graded in the check step.
4. The first reply showed **16.4 s**. The server log shows the reply started 0.28 s after his turn was handed
   over; Pipecat's latency clock had started at a sound he made during the greeting. Readings that start before
   the turn they time are now dropped (`voice.plausible_latency`) instead of shown.
5. The call hit the **5-minute limit** while still checking facts (he asked for the explanation twice, about 25 s
   each), so it never reached the private question and consent. Call and session limits raised to 8 minutes
   (under Rs 50 of Twilio time at India rates).

Not yet proven: hang-up through Twilio's API mid-session, and a full session to the sealed record on a real line.

### Commit 14: the second real call reaches the sealed record
28 Nov, about 11:06 pm, same setup, with commit 13's fixes. The whole flow ran on a real line in about 4 minutes:
consent, explanation, two questions, teach-back, repair of the facts he got wrong, all five facts green, the
private question (he answered "haan", so a HOLD_REVIEW case went to the grievance officer), final consent, and the
sealed record. Reply time over 11 turns: 1.03 s to 1.45 s, plus one question at 2.54 s. No stale 16 s reading.

Commit 13's fixes held on new audio: "1052 रुपये। 95 रुपये।" (speech to text's version of "ek hazaar pachaanve")
graded within tolerance, and "56,940." answered the total.

What broke, and the fix for each (tests use the exact transcripts):
1. His teach-back was "50,000 रुपये में से। 1590. कम करने के बाद। बाकी 48410 रुपये हाथ में आएंगे". The 50,000 (the loan
   size) had no cue word, so it was placed by size as cash in hand and marked red; the 48,410 that came with
   "haath mein" was then ignored because the fact was already taken. A guess by size now gives way to a later
   number that has her own cue word. A cued wrong answer ("pachaas hazaar haath mein") still counts and stays red.
2. "52 हफ्तों तक कितने रुपये जमा करना है?" went to Gemini (2.54 s) though the instalment has a fixed answer. "kitne
   rupaye jama / bharne / dene" and "कितने रुपये जमा" now get the fixed answer.

Across both calls: median 1.34 s over 22 turns (about 1.05 s after yes or no, about 1.35 s after a number).

### Commit 15: the seal now covers her score, and "ना" means no
Found while writing the demo video: a judge-style review ran every draft script's borrower lines through the real
`Session` and every planned tamper through `scripts/verify_record.py`.
1. The seal covered only the log entries. The summary on top of a record (her first-answer score, the score after
   Samjho, each fact, consent) was not checked, so changing "right_first_answer" from 2 to 5 still printed VALID. For a
   product whose claim is a tamper-evident record, that was the most serious gap found so far. The session now appends a
   `summary` entry to the chain before it ends, and `record.verify_record()` checks the chain and that the summary on
   top equals the sealed copy. Changing the score, a fact, the extra-money answer or the consent now prints TAMPERED.
2. "ना" (and "ना।") was not read as no: `\b` does not work after a Devanagari vowel sign. In the review run a
   private-question "ना" got "Sorry, I did not catch that". It is now matched as a word of its own, with the danda
   counted as punctuation; "नाम" is still not a no.
Also learned: the teach-back prompt does not ask about deductions, so a correct answer to the follow-up question counts
as right first time. A script that wants "2 of 5" on the card must answer that question wrong first. Writing a heredoc
edit turned `\b` into a backspace character again; the hygiene test caught it and the lines were rewritten safely.

### Commit 16: natural schedule answers, and an honest goodbye
From rehearsing the demo video's exact lines through the app:
1. Samjho re-checks the schedule with "If you pay this Monday, when is the next instalment due?". The most natural
   answer, "agle somvaar" (next Monday), was not read as a schedule, so a borrower who understood would be
   re-explained and could end in a callback. When Samjho has just asked about the schedule, "next Monday", "saat din
   baad" (after seven days) and "ek hafte baad" now mean weekly, and "next month" means monthly (and is caught as
   wrong). Without that question, a day on its own is not read as a schedule.
2. The goodbye always said "Your questions will reach the lender", even when she had none. It now says so only when
   questions were passed to the lender.

### Commit 18: a new face, phase 1: the thumbprint becomes a voice
The interface is being rebuilt in phases. Three static directions (a loan paper, voice as an editorial transcript, an
Indian Railways station board) were built as mockups and rejected by the builder as "okayish". Two immersive ones
followed; he chose "the thumbprint becomes a voice" with one effect from the other ("spoken into being": numbers
assembling out of the voice). Design work followed the Impeccable design skill (pbakaus/impeccable).

Phase 1 replaces the landing: an ink-drop intro; a WebGL2 shader of a living fingerprint (`web/js/voicefield.js`,
raw WebGL, no library); a four-chamber scroll story (the thumbprint, "pseudo consent" with Rs 50,000 counting down to
Rs 48,410, "she says it back" with a voice note in an AI stand-in voice, and the ridges unwinding into sound waves);
then the real start options with their real reasons from /api/status. Smooth scrolling and choreography use GSAP
3.13.0 (ScrollTrigger, SplitText) and Lenis 1.3.11, pinned on jsDelivr. The session view keeps its old layout with
the new colours until phase 2. A typed session still runs to a sealed record at 1440 px and 360 px.

### Commit 19: a new face, phase 2: the live session inside the print
The session view is rebuilt on the same events (`say`, `heard`, `fact`, `case`, `record`, `latency`, `state`). Turns are
voice-note bubbles (Samjho left, her right) with the real reply time per turn. The five facts are five numbered rings of
the fingerprint, each with a leader line to its row; a row keeps her first verdict beside the current one ("explained
again 2x"). The other design's signature effect is in: when code marks an amount, the figure she said (her
Rs 50,000, or her words "har mahine") assembles out of grains inside the print in red, amber or green, then flies into
its ring and row (`web/js/livefx.js`, one 2D canvas that runs only while a figure is on screen; 2,600 grains on a laptop,
1,100 on a phone; off under reduced motion). The seal closes with the real hash around the ring. Checked by hand with a
typed session: the wrong teach-back formed Rs 50,000 in red and "har mahine" from her words, and the rings lit to
match. Also fixed from review: animated headings keep their accessible name, and the "keys not set" note appears only
when a key is actually missing.

### Commit 20: a new face, phase 3: her real voice moves the print
Two AnalyserNodes now live in the browser voice's existing AudioContext: one gets a second connection from every buffer
of Samjho's speech (the gapless queue, `clearPlayback` and the echo gate are untouched), the other taps the mic before
the worklet through a gate that closes whenever the mic is muted. Both end in a zero-gain sink, so nothing extra is
heard. The print, the voice-note waveforms (`web/js/voicenotes.js`) and the grain energy of the number effect follow the
real audio. Replays route their recording through the same analysers, and tapping a voice note seeks the replay there.
Phone mode drives the print from the call's events. Measured on a real browser-voice session with a fake microphone:
Samjho's level peaked at 0.69 to 0.81 while he spoke; reply time median 1.06 s and 1.09 s against 1.05 s before the
change, so the visuals cost the voice nothing measurable. Not yet tried: a real person's microphone through this build.

### Commit 21: a new face, phase 4: the seal, the record, phone and replay
The end of a session now closes the print into one ring with the real SHA-256 written around it and her two scores in
the centre, then opens the record card at its top: case badge, her consent in her own words, both scores with a mark
per fact, each fact's first answer and how often it was explained again, the hash in readable groups, Download, and the
verify command with a copy button. Declined and not-started sessions end calmly with no seal ring and still offer the
record. The phone view gained a call card (placing, ringing, connected with a timer, ended, not answered, failed) and a
clearer consent line; the replay view got its own player with the voice notes as markers on the scrubber and 1x, 1.5x,
2x speed, under a badge that is always visible. New session tears everything down (mic, sockets, audio contexts,
animation loops) so sessions can run back to back without a reload. Checked: six downloaded records (sealed, declined,
not started, at 1440 px and 360 px) all print VALID; one with its first score edited prints TAMPERED. Known gap: there is
no way to hang up a call from the page yet, so the card says to hang up on the phone (closed right after by 6a83bbc and
41be6a8: `POST /api/call/end` and an End call button).

### Commit 22: an audit and polish pass on the new face
Checked in headless Chrome (muted) at 1920, 1536x730, 1440, 1366x625, 1280x650, 1024x600, 390, 360 and 320 px, with
reduced motion, with WebGL turned off, and with a 4x slower CPU. Fixed:
1. On short screens (1536x730, 1366x625, 1280x650) the tallest chamber, "So she says it back", sat partly under the
   header, and as the story scrolled away its words slid behind the logo. Chambers are now centred under the header,
   their type scales with the screen's height and a chamber that still does not fit is scaled down; the header turns
   solid whenever content passes beneath it. The shade behind the story no longer shows a hard edge when it leaves.
2. Screen readers now read all four chambers in order (they fade with opacity, not visibility) with the true
   figures rather than a number mid-count; Tab moves through the story's own controls and scrolls to them. Each
   checked fact is announced, a replay seek no longer re-reads the whole conversation, and focus stays on the session
   when the answer box closes.
3. The print's shader now compiles in the background (KHR_parallel_shader_compile), which took about 1.5 s off the
   time before the page's scripts ran (DOMContentLoaded 2.4 s to about 0.9 to 1.6 s locally); scripts are deferred.
4. Without WebGL the SVG print's rings use the shader's own geometry, so the seal's hash text sits on its ring.
5. Phones: 44 px controls, a stronger shade behind the chamber text, the stacked (reduced motion) story starts under
   the print, and the session header no longer ends in a hard band.
Measured: 60 fps on the landing at 1440 and 360 px, also with a 4x CPU throttle (laptop GPU); rendering stops when
the tab is hidden; three sealed sessions and two replays back to back leave DOM nodes, listeners and tweens where
they started (heap within 0.7 MB). No console errors in any run checked; the final no-WebGL replay and phone steps were not re-run after the last edits. Text contrast against the painted shader passes AA.

### Real phone tests: what real people found (29 and 30 Nov)
Samjho called two friends at their homes from the Twilio number (friend 1 in Hindi, twice; friend 2 in Hindi,
and later in English), and the builder made English and Hindi test calls to his own mobile. Nobody was told the answers. Every problem below was heard on a
real call, has a test made from the exact words speech to text wrote, and is fixed:
1. The first call of the day sat silent for about 7 s while the voice engine loaded, and friend 1 hung up. It now
   loads when the server starts (52ad389).
2. "मैंने कुछ नहीं बोला... क्या बोल रहे थे" (I said nothing, what were you saying) was read as declining to start;
   a confused question now gets the start question again (b3fd319).
3. "50,000 में से ... के बाद 48,410" is read the way it is meant, not as two answers (5389b9b).
4. The worst one: "मैं सहमत नहीं हूँ" (I do not agree) contained "सहमत" and was sealed as consent. A yes-word
   followed by a negation is now a no, and so are "स्वीकार नहीं" and "disagree" (09aa3bf).
5. Fixing that broke "हाँ, शुरू कीजिए ना" (yes, please start): the polite "na" was read as no and ended friend 2's
   call. The polite "na" after a request verb is now ignored, and only full negation words count (4899f36).
6. Questions asked in the middle of the check were ignored; they are answered now, including the fear of recovery
   agents, compound interest, and "1590 क्या है" for any amount on the loan (c9f74ff, 60405bd).
7. Both testers found Hindi number words hard. Saying so ("numbers make no sense", "English में बोलिए") switches the
   amounts to English words while Samjho keeps speaking Hindi (37e1f6b, 1773805).
8. "Go away", "फोन काटिए", "असली इंसान भेजिए" (send a real person) now stop politely and book a callback, instead
   of looping; a report of a threat or a bribe opens a case for the grievance officer (60405bd, dad27a0).
9. Asking to hear it again ("दोहरा सकते हैं", "repeat") no longer uses up her questions (d46b530).
10. The page can hang up a call (6a83bbc, 41be6a8).
Result on friend 1's second call: 2 of 5 facts right in his first answer, 5 of 5 after Samjho, and an informed no.

From the English test call (09:28, 30 Nov; replies 1.05 to 1.52 s, one Gemini question 2.36 s):
11. "48. thousand four hundred and ten": the pause cut "48" off its "thousand", which then read as 1,410 and was
    added to the fee as a second deduction, so a right answer was graded red. A small number before a pause and an
    amount that starts with its scale word is now one amount.
12. "Could you elaborate once more", "tell me that once again" went to Gemini, which noted it for the lender
    instead of explaining again. They now get the fixed slow explanation.
13. A soft "next" never reached the speech detector and the line sat silent for almost 2 minutes. On the phone,
    12 s of silence after Samjho speaks now brings a gentle prompt for what that step needs, at most twice in a row.
From a Hindi retest on the new build (09:40, 30 Nov; 11 turns, replies 1.01 to 1.46 s):
14. At the final consent "हाँ... सहमत हूँ लेकिन एक और बार बताओगे?" (yes, I agree, but tell me once more?) and
    "इससे ज़्यादा अच्छा कोई loan होगा क्या?" (is there a better loan?) both got "sorry, I did not understand", and the
    third answer, a tired "चलो छोड़ो... सहमत हूँ" (forget it, I agree), was sealed. A question at consent is now
    answered (or noted for the lender) and consent is asked again; it is never sealed while she is still asking.
    "Is there a better loan?" has a fixed answer: compare other lenders' KFS and totals, and saying no costs nothing.
15. In "बाकी हज़ार में। 48,410 रुपये आएंगे" the bare "हज़ार" (thousand) took the cash-in-hand slot and the 48,410
    after it was ignored. A scale word said alone now gives way to an amount with a number in it.
From friend 2's call in English (09:54, 30 Nov; 8 turns, replies 1.03 to 1.39 s, informed consent):
16. "I will be taking a loan of fifty thousand and from that there will be deduction of ... I will be getting
    48410. In hand." was graded 4 of 5: the 50,000 he named as the loan took the cash-in-hand slot, so a right
    answer was marked wrong and read back to him. English "from that" now marks the amount things are taken out of
    (like "में से"), and the loan's own amount right after "loan of" is the loan, not her answer. "50,000 in hand"
    is still red.
17. "How did the calculation of 56940 come?" got "56,940 is the total you repay", which he had just been told; he
    had to ask a third time and used up his questions. How the total is made now gets the sum (52 weekly
    instalments of Rs 1,095) and the extra as interest, about 32.8 percent a year.
From friend 1's whole call read again, line by line (29 Nov; the audio stays private):
18. Getting an answer right felt like nothing: Samjho went straight to the next question. A right answer in the
    check now gets warm praise that changes each time ("हाँ, बिल्कुल सही!", "बहुत बढ़िया!", "शाबाश"), a close one
    "करीब-करीब!" (almost), and a second try "चलिए, एक बार और ध्यान से सुनिए". The teach-back praise is warmer, and
    "आपने एक बातें" (wrong plural) is now "एक बात". A question in the explanation opens with "अच्छा सवाल".
19. He asked three times to hear it again and heard the same long paragraph three times. The third request now goes
    one small question at a time, which is the explanation in pieces.
20. "repeat करने बोला, ये क्या चल रहा है?" at the teach-back was graded as an answer with nothing right, and he was
    moved on before he could say it back. A question or "say it again" there is answered and he gets his turn again.
21. "आप बताइए, मेरे से गिनती नहीं होती, बहुत मुश्किल है" (you tell me, I can't count, it is hard) got the same
    line and question again. Now: "that is all right, it does feel hard, and you do not need to work it out", then
    the figure, then the question.
22. He reported a threat and a promised PlayStation 5 and asked "will I get it?". The report reached the grievance
    officer but his question was not answered. Now Samjho says nobody may threaten him (RBI rules) and that no gift
    comes with a loan; only the KFS is true.
23. "यह बहुत गंदा loan है... इससे अच्छा loan नहीं दे सकते?" (a bad loan, is there a better one?) now gets "I hear
    you" and the better-loan answer before consent is asked again, and "किस्त plan बढ़ाना" (a longer plan) gets
    what a longer plan means: smaller instalments, more interest in total.
Tests 799, utterance eval 71 of 71 with no false passes.

### Hardening against how people really talk (30 Nov)
Four reviews ran in parallel: a borrower simulator (171 realistic long, rambling, code-mixed answers fed through the
real Session, 76 judged failures, 21 critical), a code audit of every pattern and branch (19 confirmed bugs, 10
critical), a field review against RBI microfinance rules, DPDP and deployment realities, and a critique from ChatGPT
and Gemini of the anonymised transcripts. The rule taken from all four: when in doubt, never seal.
1. Consent fails closed. "हाँ ठीक है लेकिन पति से पूछना पड़ेगा" and "let me think" are recorded as deferred with a
   callback; "सहमत हूँ लेकिन भर नहीं पाऊँगी" opens an AFFORDABILITY_REVIEW and is not sealed; "हाँ बोल दो madam"
   (someone answering for her) asks for her own words once, then is not sealed; a tired, forced or conditional yes
   ("चलो छोड़ो, सहमत हूँ", "मजबूरी है, हाँ") hears "saying no is completely fine" once and is not sealed if it comes
   back the same. "ji nahi" and "haan samajh liya, par nahi lena" are refusals; "koi baat nahi", "no problem" and
   "I agree" are no longer misread; a yes and a no in one answer decide nothing. "Not now, call later" at the start
   books a later call. Three unusable answers in a row end kindly with a callback instead of looping.
   Simulator: 13 of the failures fixed, none newly failing.

2. Only a request aimed at Samjho ends the call. Asides to family ("बेटा परेशान मत करो, मम्मी फ़ोन पर है"), negations
   ("Don't hang up", "समय बर्बाद नहीं करना चाहती, जल्दी बताइए"), "मुझे किसी और से बात नहीं करनी, आप ही बताइए" and
   her own goodbye after a clear yes no longer end it; "I want to talk to someone from the bank", "किसी इंसान से बात
   करनी है", "बस करो" and "call me later" now do. A dropped or timed-out call is sealed as incomplete with a
   callback, so a report made before the drop is kept. The record card names every fail-closed outcome
   (deferred, not sealed, call later, call dropped) and the affordability review. Simulator: 22 fixed in total.

3. Private means private. Before the private question Samjho now asks whether she is alone; if the husband or the
   officer is near ("पति पास में बैठे हैं", "बाद में"), the question is not asked, a callback is booked to ask her on
   her own, and the record says "not asked", never "no coercion". A concrete demand is a report even after "नहीं नहीं"
   ("...बस वो बोले थे कि 500 दे देना चाय पानी के लिए" was recorded as no); "ji nahi", "sab theek hai" and "nobody
   asked" no longer raise a false hold, and her own promise ("maine vaada kiya hai ki bharungi") is not theirs. A
   demand mentioned at any point in the call is held at once, and a worry about paying ("itna har hafte nahi bhar
   paungi") opens an AFFORDABILITY_REVIEW with the 50%-of-income rule wherever it is said, then the same question
   is asked again. Samjho remembers the last question it asked for this. Simulator: 28 fixed in total.

4. The grader fails closed on how people answer. A self-correction takes the value she ends on ("हाथ में
   48,410... नहीं, पूरे 50,000" was a false green, now red; "hafte... nahi nahi, har mahine" is monthly); a number she
   negates ("48,410 nahi, pura 50,000") or only repeats from Samjho ("aapne bola 48,410, lekin...") is not her
   answer; two amounts for one fact that would grade differently ("56940 ya shayad 59640") are amber, while "56940
   ya 57 hazaar kuch" is still green; cash in hand must be within 1% to be green (47,000 is now "almost", the
   classic 50,000 stays red). Someone else answering for her ("भैया मैं बताता हूँ, इसके हाथ में...", "bol do madam")
   is not graded; she is asked in her own words, and a second time books a callback. "bima", "har saat din" and
   "every Monday" are read. Utterance eval still 71 of 71 with no false passes. Simulator: 39 fixed in total.

5. Buried questions, colloquial numbers, tone and endings. Fixed answers for a missed instalment ("agar kisi
   hafte nahi bhar payi to?"), "monthly kitna?" and "week or month?" (weekly, about Rs 4,745 a month), "where do I
   pay?" (in writing, always a receipt), "why is the total so high?", and "the full fifty thousand in my hand?"
   (no: 48,410). "Ten ninety-five", "fifteen ninety", a restarted "एक हज़ार... एक हज़ार पंचानवे", "हर सात दिन" and
   "kuch nahi katega, poora milega" (now red) are read. An emphatic "नहीं नहीं, आप शुरू करिए" or "No no, I agree" is a
   yes; "मैडम बोलो नहीं" at the private question is not a clean no; "kya matlab?" gets the question in plainer words;
   "kya bola?" repeats the last question; a question inside the teach-back is answered. Tone: no score read aloud,
   "someone close at home" instead of "your daughter", up to five questions, and every ending of the final question
   recaps the three numbers and where to complain. The intro no longer says "this conversation is private"; the
   longer-plan answer follows RBI's 2022 rules (a schedule that suits her income, no prepayment penalty).
   Result: the simulator went from 69 automatic failures to 14; the 14 left were read one by one and are either
   the new, safer behaviour (a case opened or a fixed answer given instead of a question noted, "call me later"
   booked as later), one deliberate choice ("pachas hazaar" for the total is asked again because phone audio confuses
   pachaas and pachpan) or one known limit ("forty eight four ten"). The phone pipeline passed a simulated call end
   to end (replies 1.38 to 1.44 s; the simulated hang-up was sealed as incomplete with a callback). Tests 901,
   utterance eval 71 of 71 with no false passes.

From a Hindi call on the hardened build (11:27, 30 Nov; 12 turns, replies 1.03 to 1.52 s): the new steps worked on a
real phone. "पास में मेरा दोस्त है" at "are you alone?" skipped the private question and booked a private
callback; "इससे अच्छा loan होगा क्या?" at consent got the better-loan answer and consent was asked again; the
praise had no score in it and the ending recapped the three numbers. Two bugs, fixed:
6. She spoke again 0.1 s after "कितने रुपये देना होगा?" and the interruption cancelled the reply while it was
   being made: the record logged an answer she never heard. The reply of a cancelled turn is now finished first and
   spoken with the next one, and "kitna dena" / "how much do I pay" get the fixed instalment answer.
7. "52. हफ्तों तक... 1095" graded the instalment amber as "52": the full stop and the plural "हफ्तों" hid that 52
   counts weeks. Tests 903.

8. Green now means the figure, give or take a rounding: the instalment and total bands went from 5% and 3% to 1%,
   and deductions from 10% to 2%, after "1052" passed as 1,095 on the retest. "gyarah sau", "1,600" and "57 hazaar"
   still pass; 1,052, 1,500 and 56,000 are "almost" and asked again. Tightening exposed a lucky pass ("fifty-six
   thousand nine forty" read as 56,009), so Indian-English amounts are read: "forty eight four ten" (48,410),
   "fifty six nine forty" and "...thousand nine forty" (56,940). Simulator: 69 automatic failures at the start of the
   day, 13 now, each read and explained. Tests 913, utterance eval 71 of 71 with no false passes.

Docs: the Flow log now covers 29 and 30 Nov; 156 spoken instructions (about 9,500 words) in all, none typed.

Pre-submission audit (30 Nov): a fresh clone run as a judge would (public, starts with no keys, main screen, 913
tests and the eval pass, CI's docker boot green on the last 10 pushes, 14,148 lines of our own code); a code and
security review (no secrets in the code or its history, no path traversal); a docs-against-code audit; a live-site
check; and a README review by ChatGPT and Gemini. Fixed: any visitor to the public link could save a recording that
would show as a real test session (saving replays is now off unless RECORDING_ENABLED=true); replay folders are now
ignored by git and Docker so a tester's voice cannot be committed or shipped by accident; a 300-digit typed number
crashed typing mode (no amount has more than 12 digits now, and any failed turn asks her to say it again instead
of ending the session); voice sockets from other sites are refused; the phone stream is refused when calls are
off; typing starts are rate limited and a full server says busy instead of evicting someone; a dropped call waits
for the turn in progress before sealing; a demand for money at the final question is held; Docker passes
MY_PHONE_NUMBER, SUPERVISOR_PHONE_NUMBER and RECORDING_ENABLED; loguru and google-genai are pinned; the startup
hook uses lifespan; the README gains a 60-second judge walkthrough, a troubleshooting line and honest limits on
what the seal proves. Tests 920.

Take 2 with the same volunteer (5 min 23 s, 3 of 5 first, 5 of 5 after, consent given) found four more: "कुल मिलाकर 50,000 देना है क्या?" (do I pay 50,000 in total?) was answered with what 50,000 is, after the filler "हाँ, ज़रूर" (yes, of course), which sounds like yes; a total question now gets the total, and no filler says yes. "1000 ₹95 हर हफ्ते" read as 95, then the "after that" before it made it cash in hand; a rupee sign before two digits now joins, and connectives yield to real cue words. "कितने हफ्तों तक देना होगा?" (how many weeks?) during the check went unanswered because the word for weeks looked like an answer. Tests 926, utterance eval 71 of 71 with no false passes.

The filmed volunteer call (30 Nov, 6 min, 3 of 5 on the first answer, 5 of 5 after Samjho) found two gaps. Speech to text wrote "fifty-six thousand nine hundred forty" as "56. 1000. 940" and "one thousand ninety-five" as "1. 1000 ₹95"; three-piece amounts are now joined. And at consent, "मैं पूछना चाहता हूँ... interest rate कितना है?" (I want to ask) was read as wanting time to think, so the call ended as deferred before her answer. Deferral now needs asking someone else (husband, family, home) or wanting time; asking a question is a question. Tests 923, utterance eval 71 of 71 with no false passes.

The value line added to the first screen overlapped the first beat's text at 1536x808 (the builder's full screen): the hint is one short line again, gives way on short screens, and every static file now carries a version tag so browsers fetch the latest.

CI caught one test that passed on the laptop only because its .env turned calls on; it now sets its own settings, and every test starts from no local settings, as CI does.

Fixes from a judge-style check of the live site (6bad051): the desktop first screen now says what Samjho is, visitors see plain words instead of config names, typing mode no longer jumps the page, and the record card explains its score and badge.

Docs: README and PRD brought up to date with the real-call results (13 calls, 913 tests); a judge agent found them stale.

Docs: every document checked against the code. The HLD gains a state diagram with "are you alone?" and consent that
fails closed, and lists End call; the LLD now has `MAX_QUESTIONS = 5`, every consent value, case type and ledger kind,
`POST /api/call/end`, the alone state's 0.6 s turn end and the real test counts (913: 284 flow, 544 numbers, 43 phone,
29 replay, 7 voice, 3 app, 2 hygiene, 1 eval); the PRD and roadmap mark the live link done and add what came after
(fail-closed consent, the alone check, nudges, a dropped call sealed) and what is next (an SMS recap, a case queue with
deadlines). Tests 913, utterance eval 71 of 71 with no false passes.

### The demo video (30 Nov)
The 2 min 51 s demo is on YouTube (unlisted): https://youtu.be/Qfu7QaUBOe0. It shows the two filmed calls with
the volunteer as they happened, with her consent to publish: the first answer at 3 of 5, the re-explanation, 5 of 5,
then her spoken consent and the sealed record verified (VALID, then TAMPERED after one edit). The phone number is
blurred. The consent-gate cards are labelled as test inputs on today's build, not her words. Edited with ffmpeg;
the narration was recorded by the builder. The README, PRD, roadmap and deck now count the volunteer as the third tester.

### Submitted, then shortlisted for the finale (30 Nov to 4 Dec)
Round 2 was submitted on 30 Nov: this repository, the demo video, the pitch deck and the live link. On 4 Dec the
organisers wrote that Samjho was shortlisted for the in-person finale of the national hackathon, chosen from
entries across India. The finale is on 13 Dec at Scaler's campus in Electronic City, Bengaluru: a day-long build
(check-in from 7:30 am, closing at 8 pm), then judging. The RSVP was sent on 4 Dec.

## Finale preparation, 12 Dec 2026

### Recognise refusals, deferrals, coaching and listening at final consent
In 60 synthetic off-script scenarios, nine replies incorrectly produced consent. Expanded the Hindi and English
rules and limited repeated listening cues to three attempts. Tested explicit agreements mentioning later payments
and questions about timing. The same 60 cases now show zero false consents, six grading false passes, five wrong
failures and three stalls. These are regression examples chosen to expose weaknesses.
979 tests passed. The separate synthetic grader eval matched all 71 checks on 53 phrases.

### Grade detailed explanations before "aage"
The explanation now routes a detailed early answer to the same teach-back checks. It requires three facts
including a cued cash amount or total. A question, opening acknowledgement or loan amount guessed by size
does not earn a score. In the three synthetic early replies, cash was correctly marked red and the other four
facts green. The 60 off-script cases now have zero stalls, six false passes and five wrong failures.
997 tests passed and the grader eval matched 71 of 71 checks.

### Preserve the seal through browser downloads
A timestamp ending in `.0` could lose those two characters when the browser saved the record, producing a
false tamper warning. New entries add one millisecond only when rounding lands on a whole second. Existing
records and the verifier are unchanged. A JavaScript JSON round trip kept all four synthetic records valid.
Changing one timestamp in each invalidated all four. 998 tests passed and the grader eval matched 71 of 71 checks.

### Set bounded call limits for a shared network
The first call desk reads four optional environment values. Invalid inputs fall back independently. Owner checks,
the two-call ceiling and the eight-minute call cap remain unchanged. With a fake dialler, a fourth call from one
network reached the dialler. A fake clock test allowed 20 calls and refused the 21st at a configured limit of 20.
No real calls were placed for these checks. 1,014 tests passed and the grader eval matched 71 of 71 checks.

### Recheck ambiguous replies and preserve repair rounds
A question containing a figure, alternative schedules, and competing amounts no longer earn credit in the
tested examples. Filler replies keep the last real evidence. Three in a row flag a callback. Added digit runs,
split amounts and a narrowly scoped subtraction form. Checked all 60 synthetic scenarios again. All met their
specified expectations, including the existing rounding tolerances. These cases guided the changes and do not
estimate field accuracy. 1,043 automated tests passed and the separate eval matched all 71 checks.

## Finale build, 13 Dec 2026

### Projector view and verification challenge
Added a no-CDN stage with live subtitles, per-fact checks and rules, access-controlled demo phone, and a typed
hang-up that seals an incomplete session. Nine labelled examples exercise the real rules without a call.
A browser exercise took a synthetic typed reply from four correct facts to five and recorded a refusal.
The original verified, a changed copy failed and the original verified again. 1,056 tests passed, eval 71 of 71.

### 13 Dec 2026 | Review queue and printable summary

- Added a memory-only queue for up to 500 records. Live tests use the same finish path on typed, mic and phone channels. The queue separates the score, decision, flags and suggested next step. No case is sent anywhere.
- Checked all nine synthetic outcomes in both scripts. Added access, privacy, filtering, failure and isolation tests. The queue never returns borrower quotes.
- Chrome at 1440 by 900 and 390 by 844. A typed five-out-of-five refusal opened its matching record. The original and stored copy verified. Editing a disposable copy failed verification. A dropped typed session appeared at the top without moving keyboard focus.
- 1085 tests passed. Synthetic eval 71/71. No real phone call or provider test in this change.

### 13 Dec 2026 | Second weekly loan and statement check

Added a second sample and a synthetic statement form. A mismatched payout stops before issuing a loan token.
A supported selection follows the phone or typed session into the sealed first entry. The queue shows a
statement hash instead of user-entered names. Browser mic and walkthroughs keep the first sample.

In Chrome a Rs 500 discrepancy was refused. After correction, a typed English session went from 4/5 to 5/5
and ended in refusal. The stage and review page displayed the same statement hash. The original verified,
the edited copy failed and the original verified again. A Hindi typed session on the second sample also went
from 4/5 to 5/5 and ended in agreement. Its browser export passed scripts/verify_record.py.

The original sample still matches the saved wording check across both languages and nine scenarios.
1,139 tests passed. Synthetic eval 71/71. All 60 synthetic development cases held. The phone test used a
fake dialler. No real call, routing, APR recalculation or document verification.

## 13 Dec 2026 | V2 before the finale

### Product and design

- Kept the scope to two weekly offers and a checked statement. A general financial adviser would need personal information and answers we cannot infer from the statement. Added a practice guide for both offers. A private slider shows that ₹800 leaves a ₹295 shortfall on A and ₹115 after B. Unknown penalties stay unknown.
- Added Malayalam beta on the stage for both sample loans. It checks one fact per turn and accepts a limited vocabulary. Hindi and English keep the free explanation. The decision step can read the active terms again. Added a spoken or typed reply lab that runs two endings through the actual session rules with the same five facts correct. Guide and lab stay out of the review queue.
- Generated 30 reusable synthetic explanations for guide topics in the three languages. The guide offers slower playback. Added an optional mic path for questions. Kept the examples available without keys.
- Added per-fact counts of missed explanations, repairs, unresolved answers and unasked facts. Separate example and live-test counts prevent seed examples inflating results. Added a signed printable receipt with a browser verifier and an offline verifier. The full record remains sensitive.

### What broke and how it changed

- A reported instruction to agree needed a coaching flag. Expanded the tests with pressure, negation, uncertainty and mixed-language phrases. A qualified statement about being alone could enter the private question. Changed the privacy check to require a clear answer. Long replies are rejected as a whole so the end of a refusal cannot be silently cut off.
- A synthetic Malayalam run missed a corrected payout when transcription put punctuation before the unit. Added a narrow boundary case while keeping decimals and competing amounts uncertain. A speech connection also dropped and left the worker waiting. Discard incomplete turns, bound retries and close on connection loss. Test early telephone hang-up via a fake carrier. A late browser permission response now releases cancelled audio tracks.
- A record's internal hashes can be rebuilt after an edit. The new Ed25519 signature binds a summary to the seal. An early startup order missed a locally configured key. Load settings first, then initialise once. A temporary key changes on restart. An invalid configuration disables signing.
- Restricted session control to the initiating browser. Moved review codes out of URLs, isolated local replay files, guarded request size and filtered voice logs. Updated a flagged build dependency. The updated spoken prompt deliberately changed a wording digest. Verified the old text matched the old digest before replacing it.
- See the [bug register](../bugs.md) for each cause, fix, regression test and remaining risk.

### Checks on the laptop

- 1,804 tests passed with seven dependency warnings. App statement coverage rounded to 94%. All 71 fact expectations on 53 synthetic phrases passed. The 60-case synthetic development set had zero wrong passes. These sets do not measure real-world false acceptance.
- Two complete Malayalam synthetic audio sessions on the live speech service scored 4/5 then 5/5, declined, and verified against the signed receipt. The guide handled comparison, a missed week and stop. The lab rechecked a coached reply and accepted a refusal. No physical mic, real phone call or recording was involved in these V2 runs.
- Checked 31 main browser states across 390x844, 1366x768 and 1440x900, plus denied permissions, cancellation, failed requests, an empty verifier, an incomplete session, a ₹500 statement mismatch and retry. All 30 clips decoded in Chromium. The sample receipt fit one A4 page. An edited file failed and the original still passed. Selected automated accessibility checks found no violations on the tested screens.
- The dependency scan reported no known vulnerabilities in 88 installed packages after the update. The [security notes](SECURITY.md) describe controls, remaining risks and the work needed before a pilot. Real carrier testing, a local Docker build and independent native-speaker validation remain outstanding.

## 13 Dec 2026 | Off-script review and borrower safety

### What the new checks found

The older 71 text checks and 60 adversarial examples all passed while new tests still found
unsafe answers. The first targeted review passed 42 of 57 cases. A separate reviewer later froze
35 fresh turns and saw 28 pass. After repairs the same suites passed 57/57 and 35/35 on each
of three runs. Cases used to fix the build are now regression cases. See the
[test guide](TESTING.md) and [bugs B19 to B28](../bugs.md).

### What changed

- Rejected negated amounts, conflicting labels, twice-weekly payments, alternating weeks and
  obvious duration conflicts. Kept controls for corrections, regular weekly payments and
  honest affirmative answers. Two differently worded agreements and an overnight delay now work.
- Corrected a missed threat after a denial and the false hold caused by an explicit denial.
  A repeat at the private step now checks privacy again. With lost privacy there is no automatic
  or requested read-back. Do not issue a signed agreement for a held or skipped private check.
  A refusal is still recorded. The matching examples, lab and queue tests changed with the rule.
- Stopped on a recognised wrong recipient or an opening request to stop. Reworded silence
  prompts to avoid interpreting a presence check as agreement. Removed spoken promises of real
  delivery and callbacks. Reviewed the changed scripted outputs and updated their checksum.
- Corrected repayment multiplication questions and distinguished the difference over the loan
  from the difference over cash received. Leave recognised unknown late charges or catch-up
  terms for review. Avoid presenting the processing fee as a penalty.
- Labelled the stage walkthrough as text, kept the start of long examples visible, moved keyboard
  focus to a newly revealed decision and showed open questions alongside flags.

### Verification

2,113 tests passed with seven upstream deprecation warnings. The separate synthetic evaluation
passed 71/71 with zero false passes or false failures. All 60 earlier synthetic challenge cases
held. Ruff and Pyright were clean. The repeatable browser checks passed three times at all
three viewport sizes after the focus changes.

The synthetic live English reply lab passed. Two generated Malayalam speech rehearsals then
failed the full acceptance check. The first did not capture a detailed cause. Added diagnostics
for states, grades, closure and signature status without printing words. The second showed the
service splitting a spoken instalment into a digit thousand with a Malayalam joining syllable
and a remainder. The subsequent turns were out of step. The refusal and signature survived,
but the score was only 1/5 then 2/5. Added support for that specific number construction and
14 checks including ambiguous alternatives and decimals. Live speech is still a beta path.
No real telephone or human participant was used for these checks.

A further generated Malayalam trial stopped with a runtime error. The last live retry heard
nine replies, verified the receipt at 3/5 and closed without agreement. Replaying the same
synthetic inputs offline showed that a pause after the payout label hid the initial mistake
and a space in the weekly phrase stalled the schedule check. Four of ten new tests failed
before the fix. Accepted these two word boundaries in complete answers only. All ten checks
then passed three times, including a full correction, refusal and receipt with each instalment
format. All 164 Malayalam module tests passed. No further live run after that repair. Prefer
the English mic and the Malayalam text walkthrough until the live route is rehearsed.

## 13 December | Missing payment terms and changes in privacy

### Findings

Four of 26 synthetic checks cleared an unanswered cost or timing question after a yes.
A separate set of 48 English, Hindi and mixed-language checks passed 25 at baseline and
40 after the first fix. Eighteen unsafe agreements fell to three, then zero. The final
repairs covered a Hindi charge, paying a shortfall later, a changed listener, pressure
and a request to decide later. The first new test runs caught 50 and 15 failures respectively.

### Changes and verification

- One shared missing-term rule keeps a fine or a proposed make-up payment open for review.
  Spoken answers need no question mark. A known fee or payment can still be answered.
- Stop discreetly when a new listener or coercion is reported at the final choice. Preserve
  explicit refusals and requests for time. Both synthetic sets passed three repeats, 26/26
  and 48/48. They are regression cases now. The 60 earlier challenges held.
- Temporary release extractions had duplicated pytest modules. Limit automatic discovery
  to the repository test directory. A prior check for late charge wording caught a change
  in the response. Restored the clear label while retaining the missing-term warning.
- The application suite has 2,223 tests. The separate evaluation has 71 checks on 53
  synthetic answers. No live caller or lender participated.

## 13 December | Signed review status

The first receipt checks exposed 29 failures including different terms under the same loan
ID. Version 2 binds the minimal review status to the sealed figures and decision. The queue
and issuer share one rule. An edited status hides the ticket. The legacy format remains
verifiable with no inferred status. The browser and standalone verifier use the same labels.
The status does not prove that a person reviewed a case.

The isolated receipt run passed 127 focused tests. Browser checks at three widths covered
compatibility and edited copies. Integrated suite target 2,274 tests and 71 evaluation checks.

## 13 December | Speech interruptions and recovery

The worker could catch up on an interrupted turn by playing an old private question, or
lose a refusal already recorded in the background. The browser could wait after an audio
failure without releasing its microphone. Added privacy rechecks on short answers to
unheard prompts, suppressed stale private speech and protected completed records. Added
bounded audio waits, cleanup and voice diagnostics. The browser still takes turns.

The isolated run passed 709 focused tests. Six Node lifecycle checks passed. Three generated
English reply lab rehearsals passed on the live speech service with recording and phone
disabled. First audio from socket startup took 5,859, 5,719 and 5,282 ms. The slowest replies
in each run took 812, 875 and 1,000 ms measured from the last input frame. These are six
synthetic replies on this setup. They cannot establish real caller latency. The suite now
contains 2,305 tests alongside the separate 71 evaluation checks.

## 13 December | Follow-up on unfamiliar wording

A second reviewer found four reports of unofficial demands that ended in agreement, two
disclosures of a listener missed at the last question and a request about delayed settlement.
The new checks cover intermediaries, personal gifts and number words alongside normal fees,
hypothetical questions and denials. Record the hold even when the person stops or refuses.
Stop discreetly on a recognised speakerphone or additional listener. Leave unsettled
transfer charges for review. The report change passed 699 focused isolated checks. The
combined suite contains 2,394 tests. These examples are synthetic. A rule can still miss an
unfamiliar expression.

## 13 December | Meaning around the amount

A new synthetic reviewer checked 20 replies after four other correct facts. Seven of ten
deliberately incorrect replies earned green. One valid weekly answer needed a repeat. The
fix checks who an amount belongs to, fractions, costs stated separately and schedules that
change over time. Preserve genuine itemised sums and explicit corrections. Added 73 checks.
The first 47 caught 30 failures. A further 19 caught 14, including a schedule fallback.
Seven controls cover additions and legitimate total statements. Rechecked private grade
counts against the earlier V2 build without printing or sharing any utterances. No
classification changed on that comparison. The integrated suite has 2,467 tests.

## 13 December | Compare explanations and estimate the cost of a check

The review queue already showed which fact was missed. A reviewer can now hear and compare
two versions of that fact using fictional sample A. Hindi and English have five pairs each.
One random clip can be played for a fresh listener. The facilitator records an immediate
result on this page only. Counts stay separate by fact and language. The batch calculator
includes staff time, retries and incomplete attempts. Its optional example is fictional.

The new wording endpoint initially failed all three checks before implementation. Three more
checks reproduced a short payout mistaken for a late payment. The guide and fixed answers
now recognise that wording. All 50 synthetic clips decoded. Browser checks passed at three
sizes including a discarded round, no response, invalid denominators and recalculation.
No borrower outcomes, savings or retention improvements have been measured.

One subsequent synthetic Malayalam rehearsal passed on the live service after four failures
on earlier builds. First audio arrived at 4,735 ms and the slowest reply took 1,157 ms.
All 11 turns received audio. The score went from 4/5 to 5/5, the person declined in the
script and the signature verified. A single generated run cannot establish reliability on a
human call. Keep Malayalam in beta. The suite now contains 2,473 tests.

## 13 December | Keep a pressure disclosure attached to the decision

Two reviewers independently found that a second yes could clear a coaching report. A
refusal mentioning affordability could become a delay. Added 132 checks across pressure,
new listeners, personal cash requests, affordability, denial and choice. Of the first 77
checks, 70 failed on the previous version. A further 16 of 30 exposed additional wording. Five pressure variants were then paired with five possible endings.

Move the callback flag to the first disclosure. Offer refusal or time without dictating a yes.
Suppress the recap in this path. Preserve a refusal alongside an affordability flag. Treat
unresolved conditions and longer unclassified answers conservatively. This may add unnecessary
referrals. The rule cannot detect every threat or missing term.

Rechecked all scripted cases in both languages against the previous version. Only the coached
scenario changed its speech. Updated its checksum after confirming the invitation to agree
and the recap were removed. The earlier callback test now requires the flag on the first turn
and checks there is only one. An older control let a repeated yes clear an explicit Hindi statement of compulsion. Split it from ordinary fatigue and require review. The integrated suite has 2,605 tests.

A fresh English lab rehearsal after the prompt change used two generated speech turns
through the live speech service. It closed cleanly after the refusal. First audio took
3,359 ms and the slowest reply took 844 ms. No participant or telephone was involved.

## 13 December | Separate a refusal from a confidential report

An independent set of 19 synthetic staff cases found conflicting instructions in 15.
A caller could refuse while the queue suggested another call. A stop looked like a drop.
Removed outreach promises and raw case details from the classic summary. A single rule
preserves a refusal or wait even with a hold. Staff can test a proposed step in Review.
The exercise checks the stored chain, blocks redial and approval, and changes no session.

All 13 new handoff tests failed before implementation. Added 40 local recovery checks.
Optional encrypted SQLite storage retains only recent instructions. Three drills recovered
a refusal and a private hold in a separate process after abrupt exit at close. No carrier,
human or branch participated. Storage stays off by default. The suite has 2,658 tests.

## 13 December | Does the budget cover another due date?

Added a two-turn voice exercise to both practice loans. The same weekly amount can fit four
due dates and fall short on the fifth. The second loan reverses the order. The guide shows
the arithmetic without writing a decision or claiming the speaker understands a loan.

Before implementation 21 of 30 new checks failed. The first two generated live-service
attempts did not complete the expected sequence. The second repeated the five-payment
prompt instead of recognising “Short”. Added distinct phrases, two controls and a retry
check. Rebuilt the English prompts. The 68 fixed audio files now include 18 month clips.
The suite has 2,691 tests. No person or telephone participated.

## 13 December | What happens before the final question

Independent first-time caller checks began at 22/45 and 21/62. A further 22 of 30 failed
after the first fix. Added guided recall and exit handling. Compared 18 scripted runs
before updating their digest. The teach-back prompt changed in each and two ended with
clearer permission wording for a dropped call. Later checks found early threats, payment
reports and short refusals could still lead to a clear yes. Another five of nine checks
failed when someone contradicted a previously correct amount or schedule. Reopen that
fact, keep the original answer and preserve both a later refusal and any independent hold.
Fixed a false fee answer when someone said something felt wrong.

The offline phone media exercise initially passed 3/5. A lost final prompt could still
let agreement through. Five passed after bounding writes. An early no could mean nobody
had asked for money. Require an explicit loan refusal to close before the question plays.
One old test now uses a complete refusal and separate controls cover the ambiguous no.
A failure to hang up now leaves the retry usable. No actual carrier route was exercised.

After lengthening the month exercise's cues, three consecutive four-turn English
rehearsals with generated speech passed. First audio took 4,219, 4,172 and 4,047 ms.
The slowest replies took 1,157, 1,156 and 1,109 ms respectively. Both earlier misses
remain part of the history. Device rehearsal now counts failed starts as well as retries.
The browser exercise tested a denied mic, a manual mark, reload and clearing.
The staff checks passed 19/19. The integrated Python suite has 3,152 tests.

## 13 December 2026 | Projection, payment dates and visible receipt checks

- The stage showed a call and detailed grading together. In Focus view the current exchange and five grade marks fill the screen. Escape brings back the detail. Long captions can pause an example. Browser mic levels reuse the existing audio graph. Updated working screens use the locally bundled Fraunces and DM Sans fonts with their OFL files and three original illustrations.
- The practice question used counts of due dates. The new guide calendar computes each date in the term. Sample A illustrates February and March 2027. In a narrow layout the cost crowded the balance. Stacking these figures fixed it.
- Changing a receipt already failed verification. The experiment now draws both message hashes locally and counts changed bits. Only the signature controls the verdict. No edited receipt can be saved as verified.
- Replayed 19 synthetic scenarios across the language choices, covering 142 turns. The grade marks tracked the detailed checks. Tested calendar boundaries, invalid dates, keyboard focus and phone layouts in Chrome. Six calendar tests and ten existing Node tests passed. These were synthetic tests with no handset or participant.

## 13 December 2026 | Her voice. Her choice.

- Connected the previously separate tools in a playable opening at the site root. The original screen is at `/classic`. Old `/#start` links still reach its session picker. Voice and visual assets load from this server. The story requests no microphone.
- The first chapter explains deductions. The next asks about four and five payments using the existing guide arithmetic and audio. A waveform comes from the matching clip. Its playback clock also drives falling rain and dust, with a still version for reduced motion. The last chapter runs a baseline and one alternative through the ordinary session code. It accepts only a language and a fixed ending. There are no live queue writes. A report of extra money plus the same agreement yielded private review in all three languages.
- During inspection at 320 pixels the header overflowed by three pixels. Reduced its width. Keyboard checks caught links skipped when opening the menu. A review also caught the English opener linking to a Hindi stage. Corrected both and carried the language through to the guide and lab.
- Verified the twelve fixed scripts, unavailable signing, unchanged Stage receipt, rejection of extra fields, independent signature verification and an independently computed hash difference. A follow-up test exposed a timing issue when changing reduced motion while paused. Added a CSS guard and checked both the visual layer and the asynchronous event. The three-size browser run passed, including interrupted loading, missing audio, retry and selected accessibility rules. An initial full working-tree run passed 3,175 Python tests and 16 Node tests. The 60-case adversarial suite had zero wrong passes, wrong failures or stalls. These runs used synthetic material. No physical phone call or user study was conducted.

## 13 December 2026 | Compare a weekly payment with a signed receipt

- A learner can round ₹1,095 to ₹1,100 during teach-back. A reviewer needs to see the exact ₹5
  difference and what it would mean over all 52 weeks. Added a local comparison on verified receipts.
  It never alters the original, creates a new choice or claims a collection took place.
- Added four browser-script tests with a temporary issuer. Checked matching, lower, higher and
  malformed amounts, different term lengths, older receipts, edits and failed verification.
- Checked fresh typed sessions using fictional terms on both samples in Chrome at 1366, 390 and
  320 pixels. A refusal and an extra demand stayed separate. The review exercise blocked redial
  and simple closure while preserving confidential review. No live speech or calls in this test.

## 13 December 2026 | Preserve a reported demand and a refusal

- Reproduced a false clear result on a fully understood fictional loan. A request for five
  hundred rupees could be missed at the private question even though an earlier prompt could
  recognise it. Applied the amount check there too. The first fix filtered an entire statement
  on a denial or routine fee. Independent review found it also suppressed a second demand or
  a separate threat. Revised the checks and added mixed statements with no punctuation.
- Added 105 synthetic tests covering digits, number words, Hindi, English, refusals, review flags,
  ordinary charges, denials, hypothetical questions and non-financial counts. A further pass
  caught requests in the present tense and false holds on “one more document”. All 105 passed
  in the targeted run. These tests do not measure real speech recognition or field performance.

## 13 December 2026 | Restore the hosted conversation

- The deployment passed the CI suite and gave the expected HTML and audio. A fresh browser
  could not start the story or typed session. Reproduced the HTTP 403 in a test that sends
  the public HTTPS origin over the internal HTTP hop.
- Used the exact Railway service domain to determine the browser scheme for API writes,
  watch and voice connections and Secure cookies. Added a short Git revision header to
  the health endpoint when a valid deployment SHA is available.
- Added eight release checks. Five failed before the change. The focused privacy and hosting
  run passed all 69 afterwards. Documented the public check, handset rehearsal, review
  boundaries, current diagrams, sample receipts and the proposed borrower follow-up.
  Handset testing still requires an operator with a phone.

## 13 December 2026 | Rehearse the public build and follow the money

- After the proxy change, the public health revision matched `3c9088fa64fb`. A fresh Chrome
  session played the story, exercised the calendar, declined a synthetic loan with a private
  concern, checked the ₹260 projection and rejected an edited receipt. The original restored.
  All 68 hosted sample MP3s matched the bundled files during the release checks.
- Two generated English sessions on the hosted audio socket closed with verified refusals.
  The first matched three facts. The second went from three to four. A joined English
  number in that second transcript made the total fail. Added whole-word matching for known
  tens plus units. All 11 new tests failed before the change and passed afterwards. The
  recorded synthetic text now goes from 4/5 to 5/5. This is a text regression, not a claim
  of handset success. No personal recordings were used.
- Rebuilt the README around one refusal, the four and five payment months and a signed
  comparison. Captured the actual app with fictional inputs and added setup, evidence
  limits, an architecture diagram and links to the detailed guides.

Release checks passed with 3,299 Python tests, 13 upstream warnings, 71/71 fact checks
and 20 Node tests. The 60-case synthetic challenge had no wrong passes, wrong failures
or stalls. The browser suite passed at 390, 1366 and 1440 pixels. Rendered all six
Mermaid diagrams and checked 195 relative links and image references in the public docs.

## 13 December 2026 | Let Leela test an investment by voice

The mentor asked for analysis beyond explaining terms. Added a separate English and Hindi SIP
exercise with two invented mutual fund paths. A learner can change the monthly amount, inspect
a purchase, drop the closing price and check cash after four or five weekly loan payments.
A two-question check revisits missed risk and unit concepts. A request for a recommendation
gets a boundary and a worked fictional budget. No fund feeds, orders, scoring or lender records.

Restored the violet WebGL fingerprint on the story and stage, with a fallback and reduced motion.
Updated guide, reply lab, receipt and review pages and refreshed all five README screenshots.
Added a [worked example](SIP.md), diagrams, automated browser steps and repeatable speech checks.

Generated speech revealed split commands, joined words and mixed Hindi and English unit labels.
The initial sequences did not complete the quiz. Added narrowly matched variants and retested.
Fixed repeat after a changed amount, leaving the quiz without ending practice, a stale mic state
after navigation and double rounding on the unit display. See [bugs and fixes](../bugs.md).

Release checks passed with 3,548 Python tests including 249 new SIP checks, 13 existing warnings,
71/71 loan evaluation checks and 20 Node tests. Browser checks passed at 390, 1366 and 1440
pixels. The SIP page also fit 320 pixels. Each language completed a generated seven-turn live
speech check over the browser audio transport. These runs did not test people, a room microphone
or a telephone. The 60-case loan challenge had no wrong passes, wrong failures or stalls.
Rendered seven Mermaid diagrams and checked 209 local links and images across 16 documents.

## 13 December 2026 | Scroll, listen and check the figures

Restored the changing fingerprint during the conversation and in Focus view. A mismatch, a
recheck and a match have distinct colours and text. The private decision returns to neutral.
The artwork reacts to the existing audio connection. It requires no extra mic permission.
Added four native scroll sections and localised the story and SIP controls for English, Hindi
and Malayalam beta. A tap starts narration. Added Malayalam SIP practice, bounded amount
parsing, native number words, a separate speech check and a quiz in each language.

A follow-up exposed a financial error. The old filter could accept an amount under the wrong
label. Replaced generated wording with optional topic selection. The current question can reach
Gemini. Only an allowed topic can select a local reply. Added tests using synthetic alternative
statements and malformed model output. Added an exact readback after rounded recall and taught
the Monday recheck more Hindi variants. See [bugs and fixes](../bugs.md).

The previous hosted English SIP check received audio for seven turns but missed two commands.
The hosted Hindi sequence passed. After switching to practice-specific speech hints, a generated
English sequence and a Malayalam sequence each completed all seven turns locally. They are
controlled speech checks. No recording or real caller is included.

Release checks passed with 3,726 Python tests, 13 existing warnings, 71/71 evaluation checks
and 20 Node tests. The 60-case loan challenge had no wrong passes, wrong failures or stalls.
Browser exercises passed at 390, 1366 and 1440 pixels. SIP controls and quiz were also checked
across three languages at 320, 390, 910, 1100 and 1366 pixels. Verified keyboard playback,
silent scrolling, synthetic grade reactions, reduced motion and fallback artwork.

## 13 December 2026 | One print and exact spoken amounts

Removed the full-print tint that hid simultaneous grades. The stage draws five independent
bands in WebGL or SVG and keeps a text equivalent. Private choices stay neutral. Rounded
answers keep their recall credit but now hear “Almost correct” and the statement value in
English, Hindi and Malayalam beta. Classic, replay and the review labels reflect this distinction.
A newly volunteered exact figure can replace a rounded answer while preserving the first check.

Testing words exposed a missing final “एक” in ₹29,001. Fixed it and added one-rupee tests.
A separate fictional ₹1,00,000 statement passed validation and produced ₹96,800 in hand,
50 weekly payments of ₹2,220 and ₹1,11,000 total. Verified a typed decline and record seal.
The stated APR is an input. Custom statements still require supported terms and channels.

Passed 3,824 Python tests with 13 existing dependency warnings, 71/71 evaluation checks, 20 Node
tests and all 60 challenge cases. Chrome passed the full flow and accessibility checks at 390,
1366 and 1440 pixels. Checked full motion, reduced motion and the fallback. These runs used
synthetic input. They do not measure speech recognition on a handset.

## 13 December 2026 | Restore the original conversation print

Compared the submission video with the stage. The newer panel had wider solid bands, continuous
rotation and no pointers. Restored the original spiral geometry, violet centre, five numbered
lines, separate flashes and first-answer arcs in Conversation and Focus. The animation uses
the existing WebGL renderer and browser frame clock. The stage needs no external animation
library. The introductory story, grades and loan decision stay unchanged.

The narrow canvas needed its own coordinate system to keep the pointers on the correct ridges.
Tested mixed grades and a correction, then checked that the private question removed the colours.
The static print remains available without WebGL or with reduced motion. Added browser checks for
the five pointers, first and current colours and switching motion off.

## 13 December 2026 | A continuous print and a visual guide

The cover switched straight to the small print at the chapter boundary. On phones the
artwork could disappear during that change. Separated the visual progress from the chapter
switch. The same ridges now travel with the scroll, including on the way back. A long
Malayalam cover changed height when its language picker moved, so the cover keeps its
height during the crossing. Motion preferences still take priority.

Compared the two voices with the early demo. Rose borrower replies now sit on the right
and cyan Samjho replies on the left. Stronger bands keep the five results distinct.
Added a local fingerprint tab icon to all eight pages and limited the asset list to the
new artwork. The public server still has telephone dialling and recording disabled.

Reworked the documentation around Leela’s loan, including a five-question introduction,
a ₹1 lakh statement and 20 Mermaid diagrams. Rendered all charts locally. Clarified that
a yellow rounded answer can earn recall credit and that the receipt still uses exact rupees.
The question classifier gets the question and topic instructions. The app keeps the statement.

Verified the forward and reverse transition in Chrome, the mixed answers and privacy reset,
and the three browser sizes with accessibility checks. The test run passed 3,825 Python
tests with 13 dependency warnings, 71/71 evaluation checks and 20 Node tests.

## 13 December 2026 | Explaining the cost of borrowing

Reproduced an unsupported question about ₹6,490, a fee response to a question about interest
and a late-payment answer triggered by the end of the word “lender”. The app now explains
why interest exists, checks the schedule and distinguishes the amount above the loan from
the gap above cash received. Kept the supplied APR separate from the unknown interest split.

Added two model topics and limited optional help during fact checks. An early change lost the
APR on a question about both the difference and the percentage. Restored the combined
calculation and rate answer. Tested English, Hindi, Malayalam beta and a ₹1 lakh example.
Passed 3,868 Python tests with 13 dependency warnings, 71/71 evaluation checks and 20 Node tests.
Model routing tests use simulated responses. No handset outcome is implied.

## 13 December 2026 | Recover a microphone and clarify a spoken schedule

Added a browser input watchdog and **Resume mic** on Conversation and SIP. Kept the
current socket and playback guard. An unclear privacy answer now repeats a short choice.
Removed a weekly bias from speech hints. A first weekly answer in Hindi voice gets a day
question before credit. The first version also rejected a monthly meeting next to weekly
payments. The regression suite caught that distinction and the parser now preserves it.

Cost answers include the exact stated annual cost and explain that the separate interest rate
is absent. The SIP exercise accepts more English and Hindi questions and gives shorter help.

Verified 3,929 Python tests with 13 upstream warnings, 71/71 evaluation checks and 27 Node
tests. A synthetic Hindi Chrome conversation with the speech service recognised the monthly
answer, corrected it, repeated the privacy check and reached a refusal. A separate synthetic
SIP budget turn returned to listening. Phone playback quality still needs a handset check.
