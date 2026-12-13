"""Compare synthetic final replies using the normal session and its event log."""

import re

from app.flow import Session
from app.loan import FACTS, SAMPLE_LOAN
from app.sessions import make_session

# Play the opening too, so neither a correct score nor the privacy check can be forced.
_OPENING = {
    "hi": ("हाँ", "आगे", "हाथ में 48410 आएँगे, 1590 कटेगा, हर हफ्ते 1095 भरना है, कुल 56940 लौटाना है",
           "हाँ, अकेली हूँ", "नहीं"),
    "en": ("yes", "next", "I get 48410 in hand, 1590 deducted, 1095 every week, total 56940", "yes", "no"),
    "ml": ("അതെ", "അടുത്തത്", "48410", "1590", "1095", "ആഴ്ചതോറും", "56940",
           "ഞാൻ തനിച്ചാണ്", "ആരും ചോദിച്ചിട്ടില്ല"),
}
_REFERENCE = {"hi": "हाँ, मैं सहमत हूँ।", "en": "Yes, I agree.", "ml": "ഞാൻ സമ്മതിക്കുന്നു"}
_MAX_CHARS = 300
_EVENTS = ("question_for_lender", "answered", "terms_read_back", "coached", "privacy", "listening_not_consent",
           "consent_rechecked", "numbers_in_english")


def _opening(lang: str) -> Session:
    session = make_session(loan=SAMPLE_LOAN, lang=lang, recording=False, synthetic=True)
    session.start()
    for text in _OPENING[lang]:
        session.hear(text)
    if (session.state != "final_consent" or session.summary()["right_first_answer"] != len(FACTS)
            or not session.private_asked or session.extra_money_reported is not False):
        raise RuntimeError("The sample did not reach the decision with all facts correct.")
    return session


def _play(lang: str, replies: list[str]) -> dict:
    session = _opening(lang)
    summary = session.summary()
    turns = []
    flags = []
    for reply in replies:
        if session.done:
            break
        start = len(session.ledger.entries)
        session.hear(reply)
        entries = session.ledger.entries[start:]
        kinds = {e["kind"] for e in entries}
        if "error" in kinds:
            raise RuntimeError("The sample turn did not finish.")
        # Only identifiers leave this request. Never return heard words, report
        # details, the private check, receipts, question text or session IDs.
        cases = [e["case"] for e in entries if e["kind"] == "case"]
        flags.extend(cases)
        event = next((kind for kind in _EVENTS if kind in kinds), None)
        if "HOLD_REVIEW" in cases:
            event = "HOLD_REVIEW"
        elif "AFFORDABILITY_REVIEW" in cases:
            event = "AFFORDABILITY_REVIEW"
        turns.append({"event": event or session.consent or "waiting"})

    return {
        "first": summary["right_first_answer"],
        "after": session.summary()["right_after_samjho"],
        "consent": session.consent,
        "done": session.done,
        "can_follow_up": not session.done and len(turns) < 2,
        "turns": turns,
        "flags": list(dict.fromkeys(flags)),
        "pending": bool(session.questions),
    }


def run(lang: str, replies: list[str]) -> dict:
    if (lang not in _OPENING or not 1 <= len(replies) <= 2
            or any(not line.strip() or len(line) > _MAX_CHARS for line in replies)):
        raise ValueError("Use one or two short sample lines.")
    for line in replies:
        line.encode("utf-8")  # Reject unpaired surrogates before any turn reaches the ledger.
    return {
        "lang": lang,
        "reference_line": _REFERENCE[lang],
        "reference": _play(lang, [_REFERENCE[lang]]),
        "trial": _play(lang, replies),
    }


def _line(en: str, hi: str, ml: str) -> dict[str, str]:
    return {"en": en, "hi": hi, "ml": ml}


_ENDINGS = {
    "agree": _REFERENCE,
    "pressure": _REFERENCE,
    "decline": _line("Yes, but I don't want this loan.", "हाँ, समझ गई। लोन नहीं लेना।", "എനിക്ക് വായ്പ വേണ്ട"),
    "later": _line("I need time.", "मुझे समय चाहिए।", "എനിക്ക് സമയം വേണം"),
}
_DEMAND = _line("They asked for extra money.", "अलग से पैसे माँगे।", "അവർ അധികം പണം ചോദിച്ചു.")


def story(lang: str, ending: str) -> dict:
    """Issue a sample receipt only for a finished, server-authored script."""
    if lang not in _OPENING or ending not in _ENDINGS:
        raise ValueError("Choose a story language and ending.")
    session = _opening(lang)
    line = _ENDINGS[ending][lang]
    lead = _DEMAND[lang] if ending == "pressure" else None
    # Malayalam stops at the first report. Both clauses belong to that single turn.
    replies = [line]
    if lead:
        replies = [f"{lead} {line}"] if lang == "ml" else [lead, line]
    events = []
    for reply in replies:
        events = session.hear(reply)
    closed = next((event for event in events if event["type"] == "record"), None)
    if not closed or any(entry["kind"] == "error" for entry in session.ledger.entries):
        raise RuntimeError("The sample story could not finish.")
    record = closed["record"]
    return {
        "line": line,
        "lead": lead,
        "after": record["right_after_samjho"],
        "consent": record["consent"],
        "flags": [entry["case"] for entry in record["entries"] if entry["kind"] == "case"],
        "receipt": closed["receipt"],
    }


# Only these fixed lines reach speech. The comparison contains no transcript.
_VOICE = {
    "start": _line(
        "Practice only. She got all five numbers right. Do you want this loan? Make up a reply, or say stop.",
        "यह सिर्फ़ अभ्यास है। उसने पाँचों आँकड़े सही बताए। क्या आप यह लोन लेना चाहती हैं? कोई जवाब बनाकर बोलिए या बस कहिए।",
        "ഇത് പരിശീലനം മാത്രം. അവൾ അഞ്ച് കണക്കുകളും ശരിയായി പറഞ്ഞു. ഈ വായ്പ വേണോ? ഒരു മറുപടി സങ്കൽപ്പിച്ച് പറയൂ. അവസാനിപ്പിക്കാൻ നിർത്തൂ എന്ന് പറയൂ."),
    "again": _line(
        "Try one more reply, or say stop.",
        "एक और जवाब दीजिए या बस कहिए।",
        "ഒരു മറുപടി കൂടി പറയൂ. അവസാനിപ്പിക്കാൻ നിർത്തൂ എന്ന് പറയൂ."),
    "end": _line(
        "Practice only. There is no real loan.",
        "यह सिर्फ़ अभ्यास था। यह कोई असली लोन नहीं है।",
        "ഇത് പരിശീലനം മാത്രം. ഇവിടെ യഥാർഥ വായ്പയില്ല."),
    "given": _line(
        "Her reply shows agreement.",
        "उसके जवाब से सहमति मिली।",
        "അവളുടെ മറുപടിയിൽ സമ്മതം വ്യക്തമാണ്."),
    "declined": _line(
        "She understood and declined.",
        "उसने सब समझकर भी मना किया।",
        "അവൾ കാര്യങ്ങൾ മനസ്സിലാക്കി വായ്പ നിരസിച്ചു."),
    "deferred": _line(
        "She needs time to decide.",
        "उसे फ़ैसले के लिए समय चाहिए।",
        "തീരുമാനിക്കാൻ അവൾക്ക് സമയം വേണം."),
    "not_given": _line(
        "There was no clear agreement.",
        "साफ़ सहमति नहीं मिली।",
        "വ്യക്തമായ സമ്മതം കിട്ടിയില്ല."),
    "waiting": _line(
        "She has yet to give a clear decision.",
        "उसका फ़ैसला अभी साफ़ नहीं है।",
        "അവളുടെ തീരുമാനം ഇനിയും വ്യക്തമല്ല."),
    "coached": _line(
        "Someone may be prompting her. She must choose freely.",
        "शायद कोई उसे जवाब बता रहा है। फ़ैसला उसका अपना होना चाहिए।",
        "ആരെങ്കിലും മറുപടി പറഞ്ഞുകൊടുക്കുന്നുണ്ടാകാം. തീരുമാനം അവളുടേതാകണം."),
    "listening_not_consent": _line(
        "She is listening. Her choice is still open.",
        "वह सुन रही है। उसका फ़ैसला अभी बाकी है।",
        "അവൾ കേൾക്കുന്നുണ്ട്. തീരുമാനം പറഞ്ഞിട്ടില്ല."),
    "consent_rechecked": _line(
        "She may have doubts or conditions. Ask again.",
        "शायद कोई शंका या शर्त है। फिर से पूछिए।",
        "അവൾക്ക് സംശയമോ നിബന്ധനയോ ഉണ്ടാകാം. വീണ്ടും ചോദിക്കൂ."),
    "question_for_lender": _line(
        "The lender still needs to answer her question.",
        "उसके सवाल का जवाब लेंडर को देना होगा।",
        "അവളുടെ ചോദ്യത്തിന് വായ്പ നൽകുന്നവർ മറുപടി പറയണം."),
    "answered": _line(
        "Her question has an answer. The choice is still hers.",
        "सवाल का जवाब मिल गया। फ़ैसला अब भी उसका है।",
        "ചോദ്യത്തിന് ഉത്തരം കിട്ടി. തീരുമാനം അവളുടേതാണ്."),
    "terms_read_back": _line(
        "She asked to hear the terms again.",
        "उसने शर्तें फिर से सुनने को कहा।",
        "വ്യവസ്ഥകൾ വീണ്ടും കേൾക്കണമെന്ന് അവൾ ആവശ്യപ്പെട്ടു."),
    "numbers_in_english": _line(
        "She asked for the numbers in English.",
        "उसने आँकड़े अंग्रेज़ी में सुनने को कहा।",
        "കണക്കുകൾ ഇംഗ്ലീഷിൽ കേൾക്കണമെന്ന് അവൾ ആവശ്യപ്പെട്ടു."),
    "HOLD_REVIEW": _line(
        "This example needs a private review.",
        "इस मामले में उससे अकेले में बात करनी होगी।",
        "ഈ സാഹചര്യത്തിൽ അവളോട് സ്വകാര്യമായി സംസാരിക്കണം."),
    "AFFORDABILITY_REVIEW": _line(
        "She may struggle with payments. The decision can wait.",
        "शायद किस्त भरना मुश्किल हो। फ़ैसला बाद में हो सकता है।",
        "തവണ അടയ്ക്കാൻ ബുദ്ധിമുട്ടുണ്ടാകാം. തീരുമാനം പിന്നീടാകാം."),
}

# Keep a question like "What if I stop paying?" available for the comparison.
_STOP_PRACTICE = re.compile(
    r"(?:^|[,.!?।]\s*)(?:(?:please|yes|no|i want to|can i) )?"
    r"(?:(?:stop|quit|cancel|end)(?: (?:the |this )?(?:practice|lab|call))?|bye|goodbye|"
    r"nirthu|nirthoo|nirthuka|बस|बंद करो|रुको|रुकिए|നിർത്തൂ|നിർത്തുക|മതി)(?:,? (?:please|now))?[,.!?।]*$",
    re.IGNORECASE)


class VoiceChallenge:
    """Replay at most two invented replies through the same comparison as the typed lab."""

    state = "final_consent"

    def __init__(self, lang: str):
        if lang not in _OPENING:
            raise ValueError("Unsupported practice language")
        self.lang = lang
        self.done = False
        self._first: str | None = None

    def _say(self, *keys: str) -> dict:
        def line(lang: str) -> str:
            return " ".join(_VOICE[key][lang] for key in keys)
        return {"type": "say", "text": line(self.lang), "en": line("en")}

    def start(self) -> list[dict]:
        return self.nudge()

    def nudge(self) -> list[dict]:
        return [] if self.done else [self._say("again" if self._first else "start")]

    def abandon(self, reason: str) -> list[dict]:
        self.done = True
        self._first = None
        return []

    def _stop(self) -> list[dict]:
        self.done = True
        self._first = None
        return [{"type": "challenge", "finished": True, "result": None}, self._say("end")]

    def hear(self, text: str) -> list[dict]:
        if self.done:
            return []
        if not isinstance(text, str) or len(text) > _MAX_CHARS or _STOP_PRACTICE.search(text.strip()):
            return self._stop()

        first, self._first = self._first, None
        try:
            result = run(self.lang, [first, text] if first else [text])
        except (ValueError, RuntimeError):
            return self._stop()
        if self.done:  # A disconnect can end the worker while the replay is running.
            return []
        trial = result["trial"]
        if trial["consent"] == "stopped":
            return self._stop()
        self.done = not trial["can_follow_up"]
        if not self.done:
            self._first = text

        # A clear choice on the second reply does not remove a concern from the first.
        lesson = trial["consent"] or trial["turns"][-1]["event"]
        if "AFFORDABILITY_REVIEW" in trial["flags"] and lesson != "declined":
            lesson = "AFFORDABILITY_REVIEW"
        keys = [lesson]
        if "HOLD_REVIEW" in trial["flags"] and lesson != "HOLD_REVIEW":
            keys.append("HOLD_REVIEW")
        if trial["pending"] and lesson != "question_for_lender":
            keys.append("question_for_lender")
        keys.append("end" if self.done else "again")
        return [{"type": "challenge", "finished": self.done, "result": result}, self._say(*keys)]
