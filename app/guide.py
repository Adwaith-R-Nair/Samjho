"""A rehearsal with two sample statements. No applicant data, model or consent path."""
import hashlib
import re
import unicodedata
from pathlib import Path

from app import payment_month
from app.lines import borrowing_cost
from app.loan import LOANS, SAMPLE_LOAN, SECOND_LOAN, Loan, public
from app.ml_numbers import words
from app.numwords import english_words, hindi_words
from app.payment import payout_gap, unpriced_question

CLIPS = Path(__file__).resolve().parent.parent / "web" / "spoken"
TOPICS = ("cash", "weekly", "late", "total", "compare", "apr")


def clip_name(lang: str, text: str) -> str:
    """Never play an old explanation after the text or the sample statement changes."""
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:20]
    return f"sample-{lang}-{digest}.mp3"


def figures(loan: Loan) -> dict:
    return dict(public(loan), fee=loan.processing_fee, insurance=loan.insurance,
                difference=loan.total_repayable - loan.cash_in_hand, apr=loan.apr_percent)


def _amount(n: int, lang: str) -> str:
    if lang == "hi":
        return hindi_words(n) + " रुपये"
    if lang == "ml":
        return words(n) + " രൂപ"
    return english_words(n) + " rupees"


def _line(en: str, hi: str, ml: str) -> dict:
    return {"en": en, "hi": hi, "ml": ml}


def summary(loan: Loan) -> dict:
    """Spoken receipt on request before a decision. The terms are read from the active statement."""
    def line(lang: str) -> str:
        cash, fee, cover, pay, total = [_amount(n, lang) for n in
                                      (loan.cash_in_hand, loan.processing_fee, loan.insurance,
                                       loan.instalment, loan.total_repayable)]
        if lang == "hi":
            return (f"फ़ीस {fee}, बीमा {cover}। कटने के बाद हाथ में {cash}। "
                    f"{hindi_words(loan.instalments)} हफ्ते तक हर हफ्ते {pay}। कुल वापसी {total}।")
        if lang == "ml":
            return (f"ഫീസ് {fee}. ഇൻഷുറൻസ് {cover}. ഇവ കഴിഞ്ഞ് കൈയിൽ {cash}. "
                    f"{words(loan.instalments)} ആഴ്ച, ഓരോ ആഴ്ചയും {pay}. ആകെ തിരിച്ചടവ് {total}.")
        return (f"The fee is {fee} and insurance is {cover}. You receive {cash}. "
                f"You pay {pay} every week for {english_words(loan.instalments)} weeks. You repay {total} in all.")
    return {lang: line(lang) for lang in ("hi", "en", "ml") if lang != "ml" or any(loan is v for v in LOANS.values())}


def _clean(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split()).strip(".,!?। ")


def recap_request(text: str) -> bool:
    # A whole request only. Never intercept a refusal, a report or a mixed answer.
    return bool(re.fullmatch(
        r"(?:please )?(?:read (?:me )?(?:my |the )?)?(?:recap|summary|receipt|read it back|read back|"
        r"repeat (?:the |my )?(?:figures|amounts|numbers|loan terms)|सारांश|हिसाब|हिसाब सुनाओ|रसीद सुनाओ|"
        r"हिसाब बताओ|hisaab sunao|hisab sunao|saara hisaab|ചുരുക്കം|ചുരുക്കി പറയൂ|കണക്ക് പറയൂ)(?: please)?",
        _clean(text)))


_INTENTS = (
    ("private", r"pin\b|otp|पासवर्ड|पिन\b|ओटीपी|password|account number|ആധാർ|ഒടിപി|[0-9]{7}"),
    ("safety", r"bribe|officer|agent|threat|pressure|extra money|demand|धमक|रिश्वत|दबाव|अफसर|കൈക്കൂലി|ഭീഷണി|നിർബന്ധ"),
    ("late", r"miss|late\b|penalt|default|struggle|can.?t pay|cannot pay|skip|shortfall|unable|कम पड़|देर|छूट|चूक|जुर्माना|nahi bhar|വൈകി|മുടങ്ങ|അടച്ചില്ല|അടയ്ക്കാൻ കഴിയില്ല|പിഴ"),
    ("unknown", r"\bbounce(?:d)?\b|बाउंस|ബൗൺസ്"),
    ("unknown", r"foreclos|prepay|early repay|tax\b|guarant|penal interest|credit score|stock|invest|eligib|माफ|मंजूर|മുൻകൂർ"),
    ("borrowing_cost", r"(?:reason|why|explain).*(?:additional|extra|charge interest|repay more)|what is interest$|"
                       r"(?:ज़?्यादा|अतिरिक्त|ब्याज|और).*क्यों|(?:kyu[n]?|kyon).*(?:extra|byaj)|"
                       r"(?:കൂടുതൽ|പലിശ).*(?:എന്തിന്|എന്തിനാണ്|എന്താണ്)|എന്തിനാണ്.*(?:കൂടുതൽ|പലിശ)"),
    ("compare", r"compar|other loan|versus|\bvs\b|both|cheaper|differen(?:t loans|ce between)|better|which loan|दोनों|तुलना|कौन सा|सस्ता|dono|sasta|താരതമ്യ|രണ്ടും|രണ്ടു വായ്പ|ഏത്"),
    ("apr", r"\bapr\b|annual rate|interest rate|ब्याज|ब्याज़|दर\b|byaaj|byaj|പലിശ|വാർഷിക"),
    ("cash", r"cash|in hand|receive|how much.*get|deduct|charge|\bfees?\b|insurance|where.*money|cut\b|payout|कट|हाथ|मिले|बीमा|फीस|haath|kateg|bima|കൈയിൽ|കയ്യിൽ|ഫീസ്|കിട്ടും|ഇൻഷുറൻസ്"),
    ("total", r"cost|total|altogether|extra|in all|overall|कुल|ज़्यादा|ज्यादा|kul|आखिर|ആകെ|മൊത്തം|കൂടുതൽ"),
    ("weekly", r"week|schedule|payment|instal+ment|\bemi\b|how often|month|किस्त|किश्त|हफ्त|सप्ताह|महीन|haft|kist|kisht|ആഴ്ച|തവണ|ഗഡു|മാസം"),
)


def intent(text: str) -> str:
    clean = _clean(text)
    if re.fullmatch(r"(?:please )?(?:stop|quit|end|bye|goodbye|बस|बंद करो|रुको|നിർത്തൂ|നിർത്തുക|മതി)", clean):
        return "stop"
    if recap_request(clean):
        return "summary"
    for name, pattern in _INTENTS:
        if name == "late" and payout_gap(clean) and not unpriced_question(clean):
            return "cash"
        if re.search(pattern, clean) or (name == "late" and unpriced_question(clean)):
            return name
    return "unknown"


_FIXED = {
    "start": _line("Practice only. Ask about fees, say compare, or say test me to try a month with your weekly payments. Say stop to finish.",
                   "ये उदाहरण हैं। फ़ीस या किस्त पूछिए। तुलना के लिए बोलिए दोनों। अभ्यास के लिए बोलिए सवाल पूछो। रुकने के लिए बोलिए बस।",
                   "ഇവ ഉദാഹരണങ്ങളാണ്. ഫീസ്, തവണ, അല്ലെങ്കിൽ താരതമ്യത്തിന് രണ്ടും എന്ന് പറയൂ. പരിശീലനത്തിന് ചോദ്യം ചോദിക്കൂ എന്ന് പറയൂ. നിർത്താൻ മതി എന്ന് പറയൂ."),
    "stop": _line("Practice finished. You haven't agreed to anything.",
                  "अभ्यास पूरा हुआ। आपने किसी लोन के लिए हाँ नहीं कहा है।",
                  "പരിശീലനം കഴിഞ്ഞു. നിങ്ങൾ ഒരു വായ്പയ്ക്കും സമ്മതം നൽകിയിട്ടില്ല."),
    "private": _line("Please keep personal numbers and passwords private. Use only the example loans.",
                     "अपने नंबर या पासवर्ड मत बताइए। सिर्फ़ उदाहरण के बारे में पूछिए।",
                     "സ്വകാര്യ നമ്പറോ പാസ്‌വേഡോ പറയരുത്. ഉദാഹരണത്തെക്കുറിച്ച് മാത്രം ചോദിക്കൂ."),
    "safety": _line("This is only a practice screen. Speak privately to the lender's grievance officer. No report has been sent.",
                    "यह सिर्फ़ अभ्यास है। लेंडर के शिकायत अधिकारी से अकेले में बात कीजिए। कोई रिपोर्ट नहीं भेजी गई है।",
                    "ഇത് പരിശീലനം മാത്രം. വായ്പ നൽകുന്ന സ്ഥാപനത്തിന്റെ പരാതിപരിഹാര ഉദ്യോഗസ്ഥനോട് സ്വകാര്യമായി സംസാരിക്കൂ. പരാതി അയച്ചിട്ടില്ല."),
    "unknown": _line("I can't answer that from these examples. Ask the lender before deciding. You can also ask me to compare.",
                     "इन उदाहरणों से इसका जवाब नहीं मिलता। फ़ैसले से पहले लेंडर से पूछिए। तुलना के लिए बोलिए दोनों।",
                     "ഈ ഉദാഹരണങ്ങളിൽ അതിന്റെ ഉത്തരമില്ല. തീരുമാനത്തിന് മുൻപ് വായ്പ നൽകുന്നവരോട് ചോദിക്കൂ. താരതമ്യത്തിന് രണ്ടും എന്ന് പറയൂ."),
    "apr": _line("APR is the yearly cost of credit including interest and charges. The first statement lists thirty-two point eight percent, the second thirty-five percent. Check how each was calculated.",
                 "ए पी आर में साल भर का ब्याज और शुल्क शामिल हैं। पहले कागज़ में बत्तीस दशमलव आठ प्रतिशत, दूसरे में पैंतीस प्रतिशत लिखा है। इसका हिसाब पूछिए।",
                 "എ പി ആർ എന്നത് പലിശയും ചാർജും ഉൾപ്പെടുന്ന വാർഷിക വായ്പാ ചെലവാണ്. ആദ്യത്തേതിൽ മുപ്പത്തിരണ്ട് ദശാംശം എട്ട് ശതമാനം, രണ്ടാമത്തേതിൽ മുപ്പത്തഞ്ച് ശതമാനം. കണക്കു ചോദിക്കൂ."),
}


def answer(topic: str, loan: Loan) -> dict:
    if topic in _FIXED:
        return _FIXED[topic]
    if topic == "summary":
        return summary(loan)
    if topic == "borrowing_cost":
        # The guide only handles the two built-in loans. Keep the extra sums
        # out of the Malayalam parser's list of accepted teach-back amounts.
        extra = {6940: "ആറായിരത്തി തൊള്ളായിരത്തി നാൽപ്പത്", 4250: "നാലായിരത്തി ഇരുനൂറ്റി അമ്പത്"}
        gap = {8530: "എണ്ണായിരത്തി അഞ്ഞൂറ്റി മുപ്പത്", 5250: "അയ്യായിരത്തി ഇരുനൂറ്റി അമ്പത്"}
        return {**borrowing_cost(loan), "ml": (
            "കടം വാങ്ങിയ പണം ഉപയോഗിക്കുന്നതിന് നൽകുന്ന തുകയാണ് പലിശ. "
            f"{words(loan.sanctioned)} രൂപ വായ്പ എടുത്താൽ ആകെ {words(loan.total_repayable)} രൂപ തിരിച്ചടയ്ക്കണം. "
            f"വ്യത്യാസം {extra[loan.total_repayable - loan.sanctioned]} രൂപ. "
            f"കൈയിൽ കിട്ടിയ തുകയുമായി താരതമ്യം ചെയ്താൽ വ്യത്യാസം {gap[loan.total_repayable - loan.cash_in_hand]} രൂപ. "
            "ഫീസും ഇൻഷുറൻസും ഇതിൽ ഉൾപ്പെടുന്നു. "
            f"ഫീസ് ഉൾപ്പെടെയുള്ള വാർഷിക ചെലവ്, എ പി ആർ, {loan.apr_percent:g} ശതമാനമാണ്. പലിശ നിരക്ക് പ്രത്യേകം നൽകിയിട്ടില്ല."
        )}

    def speak(lang: str) -> str:
        def amt(n: int) -> str:
            return _amount(n, lang)
        a, b = SAMPLE_LOAN, SECOND_LOAN
        if topic == "compare":
            return _line(
                f"The first gives {amt(a.cash_in_hand)} and needs {amt(a.instalment)} weekly. The second gives {amt(b.cash_in_hand)} and needs {amt(b.instalment)} weekly. The amounts and durations differ.",
                f"पहले में हाथ में {amt(a.cash_in_hand)}, हफ्ते की किस्त {amt(a.instalment)}। दूसरे में हाथ में {amt(b.cash_in_hand)}, किस्त {amt(b.instalment)}। दोनों की रकम और समय अलग हैं।",
                f"ആദ്യത്തേതിൽ കൈയിൽ {amt(a.cash_in_hand)}, ആഴ്ചയിൽ {amt(a.instalment)} അടയ്ക്കണം. രണ്ടാമത്തേതിൽ കൈയിൽ {amt(b.cash_in_hand)}, ആഴ്ചയിൽ {amt(b.instalment)}. തുകയും കാലാവധിയും വ്യത്യസ്തമാണ്.")[lang]
        if topic == "cash":
            fee, insurance, cash = amt(loan.processing_fee), amt(loan.insurance), amt(loan.cash_in_hand)
            return _line(f"From {amt(loan.sanctioned)}, subtract {fee} for processing and {insurance} for insurance. You get {cash}.",
                         f"{amt(loan.sanctioned)} में से फ़ीस {fee} और बीमा {insurance} कटते हैं। आपको {cash} मिलते हैं।",
                         f"{amt(loan.sanctioned)}യിൽ നിന്ന് ഫീസ് {fee}, ഇൻഷുറൻസ് {insurance} എന്നിവ കുറച്ചാൽ കൈയിൽ {cash}.")[lang]
        if topic == "total":
            extra = loan.total_repayable - loan.cash_in_hand
            total = amt(loan.total_repayable)
            # The pilot has a deliberately small, audited vocabulary for Malayalam amounts.
            gap = {8530:"എണ്ണായിരത്തി അഞ്ഞൂറ്റി മുപ്പത് രൂപ", 5250:"അയ്യായിരത്തി ഇരുനൂറ്റി അമ്പത് രൂപ"}[extra] if lang == "ml" else amt(extra)
            return _line(f"You repay {total}. That is {gap} more than the cash you receive. The fee and insurance are already in that difference.",
                         f"कुल वापसी {total}। यह हाथ में मिली रकम से {gap} ज़्यादा है। इस अंतर में फ़ीस और बीमा शामिल हैं।",
                         f"ആകെ തിരിച്ചടവ് {total}. കിട്ടിയതിലും {gap} കൂടുതൽ. ഫീസും ഇൻഷുറൻസും ഈ വ്യത്യാസത്തിൽ ഉൾപ്പെടും.")[lang]
        due = amt(loan.instalment)
        if topic == "late":
            return _line(f"With nothing set aside for one week, you would be short {due}. The late fee is unspecified. Ask the lender what would happen before you decide.",
                         f"एक हफ्ते के लिए पैसे न हों तो {due} कम पड़ेंगे। देरी का शुल्क यहाँ लिखा नहीं है। फ़ैसले से पहले लेंडर से पूछिए।",
                         f"ഒരു ആഴ്ച പണമില്ലെങ്കിൽ {due} കുറവാകും. വൈകിയാലുള്ള പിഴ ഇവിടെ പറഞ്ഞിട്ടില്ല. തീരുമാനത്തിന് മുൻപ് വായ്പ നൽകുന്നവരോട് ചോദിക്കൂ.")[lang]
        if topic != "weekly":
            raise ValueError("Unknown topic")
        return _line(f"You pay {due} each week for {english_words(loan.instalments)} weeks. A month can have four or five due dates.",
                     f"{hindi_words(loan.instalments)} हफ्ते तक हर हफ्ते {due}। एक महीने में चार या पाँच किस्तें हो सकती हैं।",
                     f"{words(loan.instalments)} ആഴ്ച, ഓരോ ആഴ്ചയും {due}. ഒരു മാസത്തിൽ നാലോ അഞ്ചോ തവണ വരാം.")[lang]
    return {lang: speak(lang) for lang in ("hi", "en", "ml")}


class Guide:
    """Voice worker protocol, deliberately independent of the consent state machine."""
    state = "guide"

    def __init__(self, loan: Loan, lang: str, month_stage: str | None = None):
        if not any(loan is v for v in LOANS.values()) or lang not in ("en", "hi", "ml"):
            raise ValueError("Unsupported guide")
        self.loan = loan
        self.lang = lang
        self.done = False
        self.last = "month" if month_stage else "start"
        self.month_stage = month_stage
        self.guess = "help"

    def _month(self, stage: str, guess: str = "help") -> list[dict]:
        data, line = payment_month.exercise(self.loan, stage, guess)
        self.last, self.month_stage, self.guess = "month", stage, guess
        return [{"type": "guide", "intent": "month", "loan": self.loan.loan_id, "month": data},
                {"type": "say", "text": line[self.lang], "en": line["en"]}]

    def _events(self, topic: str) -> list[dict]:
        self.month_stage = None
        conversation = answer(topic, self.loan)
        self.last = topic
        self.done = topic == "stop"
        return [{"type": "guide", "intent": topic, "loan": self.loan.loan_id},
                {"type": "say", "text": conversation[self.lang], "en": conversation["en"]}]

    def start(self) -> list[dict]:
        return self._events("start")

    def hear(self, text: str) -> list[dict]:
        if self.done:
            return []
        if _clean(text) in ("repeat", "again", "फिर से", "दोहराओ", "दोबारा", "വീണ്ടും", "ഒന്നുകൂടി"):
            if self.month_stage:
                return self._month(self.month_stage, self.guess)
            return self._events(self.last)
        clean = _clean(text)
        if clean in payment_month.START:
            return self._month("first")
        topic = intent(text)
        if self.month_stage in ("first", "second"):
            guess = payment_month.prediction(clean)
            if guess:
                return self._month("second" if self.month_stage == "first" else "done", guess)
            if topic == "unknown":
                events = self._month(self.month_stage, self.guess)
                events[0]["month"].pop("result", None)
                return events
        return self._events(topic)

    def nudge(self) -> list[dict]:
        if not self.done and self.month_stage in ("first", "second"):
            return self._month(self.month_stage, self.guess)
        return [] if self.done else self.start()

    def abandon(self, reason: str) -> list[dict]:
        self.done = True
        return []
