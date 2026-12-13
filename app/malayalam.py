"""Malayalam pilot. One fact per turn, two synthetic loans, no model calls."""

import re

from app import guide
from app.flow import _WRONG_RECIPIENT, MAX_QUESTIONS, MAX_ROUNDS, MAX_UNCLEAR, Session
from app.grade import Evidence, Verdict, judge
from app.loan import AMOUNT_FACTS, FACTS, SAMPLE_LOAN, SECOND_LOAN, Loan, kfs_sha256, loan_fields, truth
from app.ml_numbers import normalize, parse_fact, words


def _supported(loan: Loan) -> None:
    # The spoken forms and weekly schedule are checked only for these examples.
    if loan is not SAMPLE_LOAN and loan is not SECOND_LOAN:
        raise ValueError("Malayalam supports only the two built-in examples.")


def example_steps(loan: Loan = SAMPLE_LOAN) -> list[str]:
    """A mistaken payout, a correction and an informed refusal."""
    _supported(loan)
    return [
        "അതെ", "അടുത്തത്", f"കയ്യിൽ {words(loan.sanctioned)} രൂപ കിട്ടും",
        f"{words(loan.cash_in_hand)} രൂപ", f"{words(loan.deductions)} രൂപ",
        f"{words(loan.instalment)} രൂപ", "ആഴ്ചതോറും", f"{words(loan.total_repayable)} രൂപ",
        "ഞാൻ തനിച്ചാണ്", "ആരും ചോദിച്ചിട്ടില്ല", "എനിക്ക് വായ്പ വേണ്ട",
    ]


def _line(ml: str, en: str) -> dict:
    return {"ml": ml, "en": en}


_NEXT = _line("ചോദ്യമുണ്ടെങ്കിൽ ചോദിക്കൂ. ഇല്ലെങ്കിൽ അടുത്തത് എന്ന് പറയൂ.",
              "Ask a question, or say next to continue.")
_PROBES = {
    "cash_in_hand": _line("നിങ്ങൾക്ക് കൈയിൽ എത്ര രൂപ കിട്ടും?", "How much money will reach your hand?"),
    "deductions": _line("ഫീസും ഇൻഷുറൻസും കൂടി എത്ര രൂപ കുറയ്ക്കും?",
                        "How much will be deducted for the fee and insurance together?"),
    "instalment": _line("ഓരോ തവണയും എത്ര രൂപ അടയ്ക്കണം?", "How much do you pay each time?"),
    "frequency": _line("എത്ര ഇടവിട്ടാണ് തവണ അടയ്ക്കേണ്ടത്?", "How often must you pay an instalment?"),
    "total": _line("എല്ലാ തവണയും ചേർത്ത് ആകെ എത്ര രൂപ തിരിച്ചടയ്ക്കണം?",
                   "How much will you repay altogether?"),
}
_ALONE = _line("ഇനി ഒരു സ്വകാര്യ ചോദ്യം ഉണ്ട്. ഇപ്പോൾ നിങ്ങൾ തനിച്ചാണോ? അതെ അല്ലെങ്കിൽ ഇല്ല എന്ന് പറയൂ.",
               "I have a private question. Are you alone right now? Say yes or no.")
_PRIVATE = _line("പറഞ്ഞ തുകയ്ക്ക് പുറമെ ആരെങ്കിലും നിങ്ങളോട് പണം ചോദിച്ചോ?",
                 "Did anyone ask you for extra money beyond the stated amounts?")
_PRIVATE_REMINDER = _line("ഇപ്പോഴും തനിച്ചാണെങ്കിൽ മാത്രം കഴിഞ്ഞ ചോദ്യത്തിന് മറുപടി പറയൂ. നിർത്തൂ എന്നും പറയാം.",
                          "Only answer the last question if you are still alone. You can also say stop.")
_FINAL = _line("ഈ വ്യവസ്ഥകളിൽ വായ്പ എടുക്കാൻ നിങ്ങൾക്ക് സമ്മതമാണോ? സമ്മതിക്കുന്നു എന്നോ വേണ്ട എന്നോ പറയാം. "
               "സമയവും ചോദിക്കാം. തുകകൾ വീണ്ടും കേൾക്കാൻ ചുരുക്കം എന്ന് പറയൂ.",
               "Do you agree to these terms? Say I agree, no, or ask for time. Say recap to hear the figures.")
_AGAIN = _line("വ്യക്തമായില്ല. ഒന്നുകൂടി പറയാമോ?", "I could not tell. Could you say that again?")
_REVIEW = _line("സമ്മതം രേഖപ്പെടുത്തിയിട്ടില്ല. ഇത് ഡെമോയിൽ കുറിച്ചുവച്ചു. തിരികെ വിളിക്കാൻ സമയം നിശ്ചയിച്ചിട്ടില്ല.",
                "No consent was recorded. I made a note in the demo. No return call was scheduled.")
_DECLINED = _line("വായ്പ വേണ്ടെന്ന നിങ്ങളുടെ തീരുമാനം രേഖപ്പെടുത്തി. നന്ദി.",
                  "I recorded your decision to decline the loan. Thank you.")
_NOT_STARTED = _line("ശരി, നമുക്ക് ഇവിടെ നിർത്താം.", "All right, we can stop here.")


def _explanations(loan: Loan) -> dict[str, dict]:
    return {
        "deductions": _line(
            f"വായ്പ {words(loan.sanctioned)} രൂപയാണ്. ഫീസ് {words(loan.processing_fee)} രൂപ. "
            f"ഇൻഷുറൻസ് {words(loan.insurance)} രൂപ. രണ്ടും കൂടി {words(loan.deductions)} രൂപ ആദ്യം കുറയ്ക്കും.",
            f"The loan is ₹{loan.sanctioned:,}. The fee is ₹{loan.processing_fee:,} and insurance is "
            f"₹{loan.insurance:,}. Together they take ₹{loan.deductions:,} off the loan at the start."),
        "cash_in_hand": _line(
            f"അതെല്ലാം കുറച്ചാൽ കൈയിൽ കിട്ടുന്നത് {words(loan.cash_in_hand)} രൂപയാണ്.",
            f"After deductions you receive ₹{loan.cash_in_hand:,}."),
        "instalment": _line(
            f"ഓരോ തവണയും {words(loan.instalment)} രൂപ അടയ്ക്കണം.",
            f"You pay ₹{loan.instalment:,} each time."),
        "frequency": _line(
            f"ആഴ്ചയിൽ ഒരിക്കൽ വീതം {words(loan.instalments)} ആഴ്ച അടയ്ക്കണം.",
            f"You pay once a week for {loan.instalments} weeks."),
        "total": _line(
            f"എല്ലാം കൂടി {words(loan.total_repayable)} രൂപ തിരിച്ചടയ്ക്കണം.",
            f"You repay ₹{loan.total_repayable:,} in total."),
    }


# Closed answers for each gate. A positive word inside a longer reply never
# opens a gate. In particular, an introductory yes is never a loan decision.
_YES = {"അതെ", "അതേ", "ആണ്", "athe", "ate", "athae", "yes"}
_NO = {"ഇല്ല", "അല്ല", "illa", "alla", "no"}
_START = _YES | {"തുടങ്ങാം", "തുടങ്ങൂ", "ശരി", "പറയൂ", "ശരി തുടങ്ങാം", "അതെ തുടങ്ങാം",
                 "thudangam", "thudangaam", "sheri", "sari", "ok", "okay", "start"}
_MOVE = _START | {"അടുത്തത്", "അടുത്തത് പറയൂ", "തുടരാം", "തുടരൂ", "മുന്നോട്ട്", "ചോദ്യമില്ല", "ഇല്ല",
                  "aduthath", "aduthathu", "aduthath parayu", "thudaram", "munnottu", "next", "continue"}
_ALONE_YES = _YES | {"തനിച്ചാണ്", "ഞാൻ തനിച്ചാണ്", "അതെ ഞാൻ തനിച്ചാണ്", "ഞാൻ ഒറ്റയ്ക്കാണ്",
                     "തനിച്ചാ", "ഒറ്റയ്ക്കാണ്", "ഒറ്റക്കാണ്", "ആരുമില്ല", "thanichanu", "njan thanichanu",
                     "njan ottakkanu", "i am alone"}
_NO_DEMAND = _NO | {"ആരും ചോദിച്ചില്ല", "ആരും ചോദിച്ചിട്ടില്ല", "ഇല്ല ആരും ചോദിച്ചില്ല",
                    "ഇല്ല ആരും ചോദിച്ചിട്ടില്ല", "ചോദിച്ചില്ല", "ചോദിച്ചിട്ടില്ല", "aarum chodichilla",
                    "aarum chodichittilla", "no one asked", "nobody asked"}
_AGREE = {"സമ്മതിക്കുന്നു", "ഞാൻ സമ്മതിക്കുന്നു", "ഞാൻ ഈ വായ്പയ്ക്ക് സമ്മതിക്കുന്നു",
          "എനിക്ക് സമ്മതമാണ്", "സമ്മതമാണ്", "എനിക്ക് സമ്മതം", "സമ്മതം",
          "sammathikkunnu", "sammathikunnu", "njan sammathikkunnu", "njan sammathikunnu",
          "enikku sammathamanu", "sammatham", "i agree", "i consent", "i agree to this loan"}
_REFUSE = _NO | {"വേണ്ട", "വായ്പ വേണ്ട", "എനിക്ക് വായ്പ വേണ്ട", "എനിക്ക് ഈ വായ്പ വേണ്ട",
                 "എനിക്ക് വേണ്ട", "ലോൺ വേണ്ട", "സമ്മതമല്ല", "എനിക്ക് സമ്മതമല്ല", "സമ്മതിക്കുന്നില്ല",
                 "ഞാൻ സമ്മതിക്കുന്നില്ല", "വായ്പ എടുക്കുന്നില്ല", "venda", "venda enikku", "loan venda",
                 "sammathamalla", "sammathikkunnilla", "i decline", "i disagree", "i do not agree"}
_STOP = re.compile(r"^മതി$|നിർത്തൂ|നിർത്തു|നിർത്തണം|നിർത്താം|ഫോൺ (?:വയ്ക്കൂ|വെക്കൂ)|വിളിക്കരുത്|"
                   r"സംസാരിക്കാൻ താൽപര്യമില്ല|ഒരാളോട് സംസാരിക്കണം|talk to a (?:person|human)|"
                   r"\b(?:nirthu|nirthoo|nirthuka|stop|hang up|end the call)\b")
_LATER = re.compile(r"സമയം വേണം|സമയം തരൂ|ആലോചി|ചോദിച്ചിട്ട്|ചോദിക്കണം|പിന്നീട്|പിന്നെ|നാളെ|ഇപ്പോൾ വേണ്ട|"
                    r"\b(?:pinne|pinnidu|naale|samayam venam|alochik\w*|later|not now|need time|let me think)\b")
_COACHED = re.compile(r"പറയാൻ പറ|നിർബന്ധി|വേറെ വഴിയില്ല|സംസാരിക്കാൻ കഴിയില്ല|"
                      r"parayan par|nirbandh|say yes|say no|no choice|told me to|forcing me")
_NOT_ALONE = re.compile(r"തനിച്ചല്ല|ഒറ്റയ്ക്കല്ല|ഒറ്റക്കല്ല|ആളുണ്ട്|കൂടെയുണ്ട്|അടുത്തുണ്ട്|കേൾക്കുന്നുണ്ട്|"
                        r"thanichalla|ottakkalla|not alone|someone is here")
_ML_WRONG_RECIPIENT = re.compile(
    r"(?:തെറ്റായ|റോങ്|റോങ്ങ്|റോംഗ്|wrong) ?നമ്പ|നമ്പർ തെറ്റി|(?:ആൾ|ആള്|ആളു) മാറി|"
    r"(?:ഞാൻ|ഇത്) (?:അവളുടെ|അവന്റെ|അവരുടെ) (?:ഭർത്താ|ഭാര്യ|സഹോദര|മക[ൻൾന]|അച്ഛ|അമ്മ)|"
    r"\b(?:number thetti|aal maari|aalu maari)\b"
)
_REPORT = re.compile(r"ഭീഷണി|കൈക്കൂലി|കമ്മീഷൻ|(?:പണം|കാശ്|രൂപ) (?:ചോദിച്ചു|വാങ്ങി|ആവശ്യപ്പെട്ടു)|"
                     r"kaikkooli|bheeshani|bribe|threat|asked for extra money")
_CANT_PAY = re.compile(r"(?:അടയ്ക്കാൻ|അടക്കാൻ|കൊടുക്കാൻ|തിരിച്ചടയ്ക്കാൻ) (?:കഴിയില്ല|പറ്റില്ല|ബുദ്ധിമുട്ട്|വയ്യ)|"
                       r"പണമില്ല|അടയ്ക്കാനാവില്ല|adakkan pattilla|can(?:not|'?t) (?:pay|afford)")
_DONT_KNOW = {"അറിയില്ല", "ഓർമ്മയില്ല", "മനസ്സിലായില്ല", "ariyilla", "ariyilla enikku",
              "i don't know", "i do not know", "not sure"}
_REPEAT = re.compile(r"(?:വീണ്ടും|ഒന്നുകൂടി|ഒന്നു കൂടി|പതുക്കെ)(?: പറയൂ| പറയാമോ)?|"
                     r"(?:please )?(?:repeat|say it again)|(?:veendum|onnukoodi)(?: parayu)?")
_QUESTION = re.compile(r"\?|എത്ര|എന്ത്|എന്താ|എന്തിന|എപ്പോൾ|എങ്ങനെ|എവിടെ|ആണോ|അല്ലേ|യാണോ|"
                       r"\b(?:how|what|when|why|ethra|etra|entha|engane|eppol|aano|alle)\b")
# Match the entire question. A question about missing a weekly payment cannot
# be answered by giving the weekly amount.
_TOPICS = {
    "cash_in_hand": (r"(?:എനിക്ക് )?(?:കൈയിൽ |കയ്യിൽ )?എത്ര(?: രൂപ)? (?:കൈയിൽ |കയ്യിൽ )?കിട്ടും|"
                     r"(?:കൈയിൽ|കയ്യിൽ) എത്ര(?: രൂപ)?|(?:kayyil )?ethra kittum|how much (?:do i get|in hand)"),
    "deductions": (r"(?:ഫീസ്|ഇൻഷുറൻസ്|കിഴിവ്) എത്ര(?:യാണ്)?|എത്ര(?: രൂപ)? (?:കുറയ്ക്കും|പിടിക്കും)|"
                   r"how much (?:is the fee|is insurance|is deducted)"),
    "instalment": (r"(?:ആഴ്ചയിൽ |ഓരോ ആഴ്ചയും )?എത്ര(?: രൂപ)? (?:അടയ്ക്കണം|അടക്കണം)|"
                   r"(?:തവണത്തുക|ഇഎംഐ|emi) എത്ര(?:യാണ്)?|what is (?:my |the )?emi|how much (?:each|every) week"),
    "frequency": r"എത്ര (?:ആഴ്ച|കാലം|തവണ)(?: അടയ്ക്കണം)?|how (?:often|many weeks)(?: do i pay)?",
    "total": r"(?:മൊത്തം|ആകെ) എത്ര(?: രൂപ)?(?: തിരിച്ചടയ്ക്കണം| തിരിച്ചടക്കണം)?|how much in total",
    "borrowing_cost": (r"പലിശ എന്താണ്|എന്തിനാണ് പലിശ(?: ഈടാക്കുന്നത്)?|പലിശ എന്തിനാണ്|"
                       r"(?:എന്തിനാണ് |എന്തിന് )?(?:[₹ ]*[0-9,]+ രൂപ )?കൂടുതൽ (?:എന്തിനാണ് |എന്തിന് )?തിരിച്ചടയ്ക്കണം|"
                       r"why (?:do i )?(?:pay|repay) more|why (?:do banks )?charge interest|what is interest"),
    "apr": r"(?:പലിശ|പലിശ നിരക്ക്|എപിആർ) എത്ര(?:യാണ്)?|what is (?:the )?(?:interest rate|apr)|palisha ethra",
}


class MalayalamSession(Session):
    def __init__(self, loan: Loan = SAMPLE_LOAN, lang: str = "ml", recording: bool = False,
                 *, synthetic: bool = False) -> None:
        _supported(loan)
        if lang != "ml":
            raise ValueError("MalayalamSession requires ml.")
        super().__init__(loan, lang, recording, synthetic=synthetic)
        self.lang = lang
        self.explanations = _explanations(loan)

    def _say(self, line: dict) -> None:
        self.ledger.append("said", **line)
        self._out.append({"type": "say", "text": line["ml"], **line})

    def start(self) -> list[dict]:
        if self.ledger.entries:
            return []
        self.ledger.append("session_start", loan_id=self.loan.loan_id, lang=self.lang, recording=self.recording,
                           loan_source=self.loan.extra.get("source", "sample"), loan=loan_fields(self.loan),
                           kfs_sha256=kfs_sha256(self.loan))
        self._state("consent")
        return self._introduce()

    def _introduce(self) -> list[dict]:
        self._say(_line("നമസ്കാരം, ഞാൻ സമ്ഝോ. ഇത് ഒരു മാതൃകാ വായ്പയാണ്. ഞാൻ വിവരങ്ങൾ പറയാം. "
                        "പിന്നെ നിങ്ങൾക്ക് മനസ്സിലായത് കേൾക്കാം. നിങ്ങളുടെ മറുപടികൾ ഡെമോയിൽ കാണാം. വ്യക്തിവിവരങ്ങൾ പറയേണ്ട.",
                        "Hello, I am Samjho. I will explain a sample loan, then listen to what you understood. "
                        "Your replies may appear in the demo. Please leave out personal details."))
        if self.recording:
            self._say(_line("നിങ്ങളുടെ അനുമതിയോടെ ഈ സംഭാഷണം ഡെമോയ്ക്കായി റെക്കോർഡ് ചെയ്യുന്നു.",
                            "With your permission this conversation is being recorded for a demo."))
        self._ask(_line("എപ്പോൾ വേണമെങ്കിലും നിർത്തൂ എന്ന് പറയാം. തുടങ്ങാമോ? അതെ അല്ലെങ്കിൽ ഇല്ല എന്ന് പറയൂ.",
                        "You can say stop at any time. Shall we start? Say yes or no."))
        return self._flush()

    def interrupted_prompt(self, text: str, *, started: bool = False) -> list[dict] | None:
        """Recognise only the pilot's own vocabulary after a missed prompt."""
        clean = normalize(text).replace(", ", " ")
        if self.state == "consent" and (not clean or clean in _START):
            self.ledger.append("start_recheck")
            return self._introduce()
        if self.state == "private" and (not clean or clean in _ALONE_YES or clean in _NO_DEMAND):
            self.ledger.append("privacy_recheck")
            self.private_asked = False
            self._state("alone")
            self._ask(_ALONE)
            return self._flush()
        if self.state == "final_consent" and not started and clean in _NO_DEMAND:
            return self.nudge()
        if ((self.state == "alone" and clean in _ALONE_YES)
                or (self.state == "final_consent" and re.sub(r"^(?:അതെ|athe|yes) +", "", clean) in _AGREE)):
            return self.nudge()
        return None

    def nudge(self) -> list[dict]:
        if self.done:
            return []
        self.ledger.append("nudged", state=self.state)
        if self.state == "private":
            self._say(_PRIVATE_REMINDER)
        else:
            self._ask_again()
        return self._flush()

    def _end(self, value: str, text: str, line: dict, callback: str = "") -> None:
        if callback:
            self._case("CALLBACK", callback)
        self.consent = value
        self.ledger.append("consent", value=value, words=text)
        self._say(line)
        self._finish()

    def _retry(self) -> None:
        self.unclear += 1
        if self.unclear >= MAX_UNCLEAR:
            self._end("not_started" if self.state == "consent" else "not_given", "", _REVIEW,
                      f"no clear answer about {self.target or self.state}")
            return
        self._say(_AGAIN)
        if self.state != "private":
            self._ask_again()

    def _help(self, text: str, clean: str) -> None:
        self.questions_asked += 1
        if self.questions_asked > MAX_QUESTIONS:
            self._end("not_given", "", _REVIEW, "she still has questions")
            return
        question = clean.rstrip(" ?")
        if _REPEAT.fullmatch(question):
            if self.state == "explain":
                for line in self.explanations.values():
                    self._say(line)
            elif self.target:
                self._say(self.explanations[self.target])
            self._ask_again()
            return
        topic = next((f for f, pattern in _TOPICS.items() if re.fullmatch(pattern, question)), None)
        if topic == "borrowing_cost":
            line = guide.answer(topic, self.loan)
        elif topic == "apr":
            rate = f"{self.loan.apr_percent:g}"
            line = _line(f"വായ്പാ രേഖയിലെ വാർഷിക നിരക്ക്, എ പി ആർ, {rate} ശതമാനമാണ്.",
                         f"The annual percentage rate on this statement is {rate}%.")
        else:
            line = self.explanations.get(topic) if topic is not None else None
        if not line:
            self.questions.append(text)
            self.ledger.append("question_for_lender", text=text)
            self._end("not_given", "", _REVIEW, "her question needs an answer before a decision")
            return
        self.ledger.append("answered", question=text, source="fixed")
        self._say(line)
        self._ask_again()

    def hear(self, text: str) -> list[dict]:
        if self.done:
            return []
        # Never truncate an apparent agreement. A qualification could follow.
        if not text or len(text) > 500 or sum(c.isdecimal() for c in text) >= 10:
            text = ""
        clean = normalize(text)
        wrong_recipient = _WRONG_RECIPIENT.search(clean) or _ML_WRONG_RECIPIENT.search(clean)
        # Redact before the ledger, live browser and replay event stream.
        # This is text redaction only. A consented audio recording is separate.
        shown = "[private]" if self.state == "private" or wrong_recipient or _REPORT.search(clean) else text.strip()
        self.ledger.append("heard", text=shown, state=self.state, target=self.target)
        self._out.append({"type": "heard", "text": shown})
        try:
            if wrong_recipient:
                if _REPORT.search(clean):
                    self._hold("possible demand for extra money or a threat")
                self._end("not_started" if self.state == "consent" else "stopped", "", _NOT_STARTED,
                          "different speaker or wrong number, verify the recipient before any contact")
            else:
                self._respond(shown, clean)
        except Exception:  # noqa: BLE001 - Fail closed on any turn fault without logging private text.
            if not self.done:
                self.ledger.append("error", state=self.state)
                self._end("not_given", "", _REVIEW, "unable to finish the check")
        return self._flush()

    def _respond(self, text: str, clean: str) -> None:
        if _STOP.search(clean):
            if _REPORT.search(clean):
                self._hold("possible demand for extra money or a threat")
            self._end("stopped", text, _NOT_STARTED, "she asked to stop")
        elif _REPORT.search(clean):
            self._report()
        elif _COACHED.search(clean) or _NOT_ALONE.search(clean):
            if self.state == "alone":
                self.private_asked = False
            self._end("not_given", "", _REVIEW, "check privately for pressure or another listener")
        elif _CANT_PAY.search(clean):
            self.afford_flagged = True
            self._case("AFFORDABILITY_REVIEW", "she may be unable to repay")
            self._end("deferred", text, _REVIEW)
        elif _LATER.search(clean):
            self._end("later" if self.state == "consent" else "deferred", text,
                      _line("ശരി, ആലോചിക്കാൻ സമയമെടുക്കൂ. സമ്മതം രേഖപ്പെടുത്തിയിട്ടില്ല.",
                            "Take your time. No agreement was recorded."), "she wants more time")
        elif self.state == "consent":
            if clean in _START:
                self._state("explain")
                for line in self.explanations.values():
                    self._say(line)
                self._ask(_NEXT)
            elif clean in _REFUSE:
                self._end("not_started", text, _NOT_STARTED)
            else:
                self._retry()
        elif clean in _REFUSE - _NO:
            self._end("declined", text, _DECLINED)
        elif self.state == "alone":
            self._alone(clean)
        elif self.state == "private":
            self._private(clean)
        elif self.state == "final_consent" and guide.recap_request(clean):
            self._read_terms()
        elif clean not in _DONT_KNOW and (_QUESTION.search(clean) or _REPEAT.fullmatch(clean)):
            self._help(text, clean)
        elif self.state == "final_consent":
            self._decision(text, clean)
        elif self.state == "explain":
            if clean in _MOVE:
                self._say(_line("ഇനി ഓരോ കാര്യമായി പറയാമോ?", "Could you tell me one thing at a time?"))
                self._ask_fact("cash_in_hand")
            elif parse_fact(clean, "cash_in_hand", require_label=True) is not None:
                self.ledger.append("early_teachback")
                self._state("teachback")
                self.target = "cash_in_hand"
                self._check(text, clean)
            else:
                self._retry()
        else:
            self._check(text, clean)

    def _ask_fact(self, fact: str) -> None:
        self._state("teachback" if fact == "cash_in_hand" else "check")
        self.target = fact
        self._ask(_PROBES[fact])

    def _check(self, text: str, clean: str) -> None:
        fact = self.target
        if fact is None:
            raise RuntimeError("No active fact to check")
        value = parse_fact(clean, fact)
        if value is None and clean not in _DONT_KNOW:
            self._retry()
            return
        self.unclear = 0
        v = judge(self.loan, fact, Evidence(fact, value, text) if value is not None else None)
        self._fact(v)
        if v.status == "green":
            expected = truth(self.loan, fact)
            if fact in AMOUNT_FACTS and v.said != expected:
                self._say(_line(f"ഏകദേശം ശരിയാണ്. കൃത്യമായ തുക {words(expected)} രൂപയാണ്.",
                                f"Almost correct. The exact amount is ₹{expected:,}."))
            else:
                self._say(_line("ശരിയാണ്.", "That's right."))
            i = FACTS.index(fact) + 1
            if i < len(FACTS):
                self._ask_fact(FACTS[i])
            else:
                self.target = None
                self._state("alone")
                self._ask(_ALONE)
        elif self.rounds[fact] < MAX_ROUNDS:
            self.rounds[fact] += 1
            self._state("check")
            near_miss = v.status == "amber" and v.reason == "close but not exact"
            if near_miss:
                self._say(_line("ഏകദേശം ശരിയാണ്.", "Almost correct."))
            if fact == "cash_in_hand":
                self._say(_line(f"വായ്പ {words(self.loan.sanctioned)} രൂപയാണ്. അതിൽ നിന്ന് "
                                f"{words(self.loan.deductions)} രൂപ കുറയ്ക്കും.",
                                f"The loan starts at ₹{self.loan.sanctioned:,}. They deduct ₹{self.loan.deductions:,}."))
            elif not near_miss:
                self._say(_line("ഒന്നുകൂടി പറയാം.", "Let me explain that again."))
            self._say(self.explanations[fact])
            self._ask(_PROBES[fact])
        else:
            self._fact(Verdict(fact, "unclear", v.said, v.quote, "still unclear after two explanations"))
            self._end("not_given", "", _REVIEW, f"explain {fact} again before a decision")

    def _alone(self, clean: str) -> None:
        if clean.replace(", ", " ") in _ALONE_YES:
            self.private_asked = True
            self._state("private")
            self._ask(_PRIVATE)
        elif clean in _NO:
            self.private_asked = False
            self.ledger.append("private_skipped", reason="she was not alone")
            self._end("not_given", "", _REVIEW, "ask again when she is alone")
        else:
            self._retry()

    def _report(self) -> None:
        self._hold("possible demand for extra money or a threat")
        self._end("not_given", "", _line(
            "പറഞ്ഞതിന് നന്ദി. ഈ ഡെമോ വഴി പരാതി അയയ്ക്കാൻ കഴിയില്ല. സുരക്ഷിതമായപ്പോൾ വായ്പ നൽകിയ സ്ഥാപനത്തിലെ "
            "പരാതി പരിഹാര ഉദ്യോഗസ്ഥനോട് നേരിട്ട് സംസാരിക്കൂ. സമ്മതം രേഖപ്പെടുത്തിയിട്ടില്ല.",
            "Thank you for telling me. This demo cannot send a complaint. When it is safe, speak directly to "
            "the lender's grievance officer. No consent was recorded.",
        ))

    def _private(self, clean: str) -> None:
        if clean in _YES | {"ചോദിച്ചു", "അതെ ചോദിച്ചു", "chodichu", "yes they did"}:
            self._report()
        elif clean.replace(", ", " ") in _NO_DEMAND:
            self.extra_money_reported = False
            self._state("final_consent")
            self._ask(_FINAL)
        else:
            self._retry()

    def _decision(self, text: str, clean: str) -> None:
        reply = re.sub(r"^(?:അതെ|athe|yes),? +", "", clean)
        if clean in _REFUSE:
            self._end("declined", text, _DECLINED)
        elif (reply in _AGREE and self.private_asked and self.extra_money_reported is False
              and not self.questions and not self.afford_flagged
              and all(v.status == "green" for v in self.verdicts.values())):
            self._end("given", text, _line("വായ്പയുടെ വ്യവസ്ഥകൾക്ക് നിങ്ങൾ സമ്മതിച്ചതായി രേഖപ്പെടുത്തി. നന്ദി.",
                                          "I recorded your agreement to these loan terms. Thank you."))
        else:
            self._retry()
