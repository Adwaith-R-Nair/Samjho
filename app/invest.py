"""Voice and text practice on two invented fund paths. No transactions or saved decisions."""
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app import invest_ml
from app.hi_numbers import parse_numbers
from app.numwords import english_words, hindi_words
from app.sip_math import simulate


class Plan(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", frozen=True)
    amount: int = Field(1000, ge=100, le=10000)
    budget: int = Field(6000, ge=0, le=50000)
    shock: bool = False
    quiz: Literal["units", "risk"] | None = None


class InvestRequest(Plan):
    lang: Literal["en", "hi", "ml"] = "en"
    question: str = Field("", max_length=300)

    def plan(self) -> Plan:
        return Plan(**self.model_dump(exclude={"question", "lang"}))


_STOP = re.compile(
    r"\b(stop|quit|bye|exit|end session|end practice|cancel|band karo|bas karo|ruko)\b"
    r"|बंद (?:करो|कीजिए|करें)|बस करो|रुको|बस$|रुक जाइए|स्टॉप"
)
_SECRET = re.compile(
    r"(?:\d[\s-]*){6}|@|\b(?:otp|o t p|password|pin|p i n|passcode|upi|u p i|pan|ifsc|cvv|card|"
    r"aadhaa?r|aadha?r|account|phone|mobile|email)\b|फोन नंबर|मोबाइल|खाता|खाते|पिन|ओटीपी|ओ टी पी|आधार|"
    r"पासवर्ड|पैन कार्ड|यूपीआई|यू पी आई"
)
_ADVICE = re.compile(
    r"\b(best|better for me|buy|sell|recommend\w*|advi[cs]e|suggest\w*|should|would you|which (?:mutual )?fund|"
    r"choose|pick|safe to|(?:can|could) (?:i|you) (?:afford|invest|put)|invest now|invest for me|place an order|"
    r"redeem|transfer|start my|open a|stock\w*|share price|real fund|live price|predict\w*|"
    r"for me|chahiye|kaun ?sa|konsa|kharid\w*|bech\w*|salah|lagau\w*)\b"
    r"|खरीद|बेच|सबसे अच्छा|बेहतर|कौन ?स[ाी]|सलाह|चाहिए|निवेश कर दो|सुझा|लगाऊ[ँं]|निवेश करू[ँं]|मेरे लिए|ट्रांसफर"
)
_RISK = re.compile(
    r"\b(?:guarant\w*|risk\w*|lose|loss\w*|safe|trust\w*|bharosa|nuksaa?n|pakka|jokhim)\b"
    r"|पक्का|नुकसान|नुक़सान|जोखिम|गारंटी|गारन्टी|सुरक्षित|घाटा|निश्चित|भरोसा|विश्वास"
)
_DROP = r"(?:20|twenty) ?(?:%|percent|per cent)"
_CRASH = re.compile(
    r"(?:what (?:(?:happens|will happen|would happen) )?if (?:the )?|show (?:me )?(?:a )?|try (?:a )?|simulate (?:a )?|apply (?:a )?)?"
    r"(?:(?:market|markets|price|prices|fund|nav|the market|the nav) )?(?:falls?|drops?|crash(?:es)?|goes down)"
    rf"(?: (?:by )?{_DROP})?(?: at the end)?"
    rf"|(?:(?:show|simulate|try) (?:me )?(?:a )?)?{_DROP} (?:market )?(?:fall|drop|crash)"
    r"|(?:अगर )?(?:बाज़?ार|मार्केट) (?:(?:20|बीस) ?(?:%|प्रतिशत) )?"
    r"(?:गिर जाए|गिर जाये|गिर गया|गिरा|गिरे|क्रैश)(?: तो)?(?: क्या होगा)?"
    r"|(?:(?:20|बीस) ?(?:%|प्रतिशत) (?:की )?)?गिरावट(?: दिखाओ)?|market (?:gira|gir jaaye|gir jaye)"
)

# Substitute a single validated numeric span. The entire remaining sentence must fit
# one role, so a duration, a second command or an unrelated figure cannot change it.
_SUM = r"(?:(?:rs\.?|inr|rupees?|रु\.?) |₹ ?)?#(?: (?:rupees?|rs|रुपये|रुपए|रुपया|rupaye|rupay|rupe))?"
_MONTHLY = r"(?:monthly|(?:a|every|per|each) month|हर महीने|प्रति माह|महीने का|महीने में|har mahine)"
_SIP = r"(?:sip|s i p|सिप|एसआईपी|एस आई पी)"
_AMOUNT = re.compile(
    rf"(?:(?:what (?:happens )?if i |i want to |i can |i would like to |i'd like to |i |let's )?"
    rf"(?:invest|put in|put|contribute)|(?:let's )?try|simulate|compare|"
    rf"show me|make it|(?:set|change) (?:my |the )?(?:monthly )?(?:{_SIP}|amount)(?: to)?|"
    rf"(?:my )?(?:monthly )?{_SIP}(?: is| of)?|amount|निवेश|(?:अगर )?मैं)?"
    rf" ?(?:{_MONTHLY} )?{_SUM}(?: {_MONTHLY})?"
    rf"(?: (?:in|into|for) (?:a |an |my )?{_SIP}| (?:का |की |ka |ki )?(?:{_SIP}|निवेश|invest)"
    rf"(?: करो| करें| करना चाहत[ाी] (?:हूँ|हूं)| करत[ाी] (?:हूँ|हूं)| karo)?| लगाओ| डालो)?"
)
_BUDGET = re.compile(
    rf"(?:(?:set|change) )?(?:my |the )?(?:monthly )?budget(?: is| to| of)? {_SUM}(?: after (?:essentials|expenses))?"
    rf"|(?:i have )?{_SUM}(?: left)? after (?:essentials|expenses)"
    rf"|after (?:essentials|expenses) (?:i have )?{_SUM}(?: left)?"
    rf"|(?:मेरा |mera )?(?:बजट|budget) {_SUM}(?: है| करो| hai| karo)?"
    rf"|(?:खर्च के बाद )?{_SUM} बचते हैं"
)

# Strip conversational framing only around supported requests. Keep "can you
# invest" and "should I" intact for the advice check. Always match the rest in full.
_POLITE = re.compile(
    r"^(?:(?:hi|hey|hello|okay|ok|नमस्ते|अच्छा)(?: samjho| समझो)?[,.]? )?"
    r"(?:(?:can|could|would) you (?:please )?(?=compare|explain|show|tell|check|help|simulate|set|change|give)"
    r"|(?:please|kindly|प्लीज़|प्लीज|कृपया|ज़रा|जरा)[,]? )?"
)
_COMPARE = re.compile(
    r"(?:compare|show me|show me the difference between|what's the difference between|what is the difference between) "
    r"(?:them(?: both)?|(?:the |these |those )?(?:two |both )?(?:mutual )?(?:funds|paths|examples)|dip and rally)"
    r"(?: for me)?|(?:इन )?दोनों (?:फंड|फ़ंड|म्यूचुअल फ़ंड)?(?:ों)? ?की तुलना (?:करो|कीजिए|बताओ)"
    r"|(?:दोनों )?(?:फंड|फ़ंड|funds) (?:compare|कंपेयर) करो|compare karo"
)
_ABOUT = re.compile(
    rf"(?:tell me (?:more )?about|explain|what is|what's|what are|how do) (?:a |an |the )?"
    rf"(?:{_SIP}s?|mutual funds?|systematic investment plans?)(?: to me| work)?"
    rf"|(?:{_SIP}|म्यूचुअल फ़?ंड|mutual fund) (?:के बारे में (?:बताओ|बताइए)|समझाओ|क्या है|kya hai)"
)
_HELP = re.compile(
    r"(?:hi|hello|hey|help|help me|hi there|hello there|good morning|good evening|नमस्ते|हेलो|हैलो)(?: samjho| समझो)?"
    r"|what can (?:i (?:say|ask|do)|you do)(?: here)?|how does this work|what is this|how do i start"
    r"|मदद करो|क्या बोलूँ|क्या बोलूं|आप क्या कर सकते हैं"
)


def _clean(text: str) -> str:
    s = unicodedata.normalize("NFC", text).lower().replace("’", "'")
    s = s.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    s = " ".join(s.split()).rstrip(" .,!?।")
    s = re.sub(r"^please,? |,? please$", "", s)
    s = re.sub(r"^(ज़्यादा|ज्यादा|अधिक|कम) units?$", r"\1 यूनिट", s)
    # STT sometimes splits a command at a pause. Leave punctuation in numbers intact.
    return re.sub(r"^(invest|budget|quiz|check|market)[.,] ", r"\1 ", s)


def _amount_command(text: str) -> tuple[str, int] | None:
    """Only accept one unambiguous whole rupee amount in a complete command."""
    if not re.fullmatch(r"[a-z0-9ऀ-ॿ ₹.,']+", text):
        return None
    numbers = parse_numbers(text)
    if len(numbers) != 1:
        return None
    n = numbers[0]
    if not n.confident or not n.value.is_integer():
        return None
    # The general speech parser permits decimals, space-grouped digits and fillers.
    # They can also be fractions or two spoken amounts. Ask again rather than guess.
    if re.search(r"\.|\d \d|(?:^| )0\d|^0,|\b(?:um+|uh+|hm+|erm?)\b", n.raw):
        return None
    command = text[:n.start] + "#" + text[n.end:]
    if _BUDGET.fullmatch(command) and 0 <= n.value <= 50000:
        return "budget", int(n.value)
    if _AMOUNT.fullmatch(command) and 100 <= n.value <= 10000:
        return "amount", int(n.value)
    return None


def _money(n: int, lang: str) -> str:
    return hindi_words(n) + " रुपये" if lang == "hi" else english_words(n) + " rupees"


class SipPractice:
    """One short-lived educational exercise per voice connection or explicit text turn."""

    state = "invest"

    def __init__(self, lang: str, plan: Plan | None = None):
        if lang not in ("en", "hi", "ml"):
            raise ValueError("SIP practice supports English, Hindi or Malayalam")
        self.lang = lang
        self.plan = plan or Plan()
        self.done = False
        self.last_reply: tuple[str, str, str] | None = None

    def _reply(self, intent: str, en: str, hi: str) -> list[dict]:
        self.last_reply = (intent, en, hi)
        p = self.plan
        model, plan = simulate(p.amount, p.budget, p.shock), p.model_dump()
        text = hi if self.lang == "hi" else en
        if self.lang == "ml":
            text = invest_ml.reply(intent, model, plan)
        return [{"type": "invest", "intent": intent, "model": model, "plan": plan, "finished": self.done},
                {"type": "say", "text": text, "en": en}]

    def start(self) -> list[dict]:
        return self._reply("start",
                           "Two fictional mutual funds. Say compare, market crash, check budget, or quiz me. "
                           f"Try {_money(self.plan.amount, 'en')} a month. No money moves.",
                           "दो काल्पनिक म्यूचुअल फ़ंड। बोलिए तुलना करो, गिरावट दिखाओ, बजट या सवाल पूछो। "
                           f"हर महीने {_money(self.plan.amount, 'hi')} का उदाहरण है। कोई असली निवेश नहीं होगा।")

    def _market(self) -> list[dict]:
        p = self.plan
        result = simulate(p.amount, p.budget, p.shock)
        dip, rally = result["paths"]

        def line(lang: str) -> str:
            paid, a, b = (_money(n, lang) for n in (result["contributed"], dip["value"], rally["value"]))
            if lang == "hi":
                start = "अंत में बीस प्रतिशत गिरावट के बाद" if p.shock else "अंत में दोनों का भाव सौ रुपये है।"
                return (f"इस उदाहरण में कुल {paid} लगाए। {start} पहले गिरने वाले फ़ंड में करीब {a}, "
                        f"पहले बढ़ने वाले में {b}। सस्ते भाव पर ज़्यादा यूनिट मिलीं। मुनाफ़ा तय नहीं है।")
            start = "After a final twenty percent drop," if p.shock else "Both finish at one hundred rupees per unit."
            return (f"In this example you put in {paid}. {start} Dip is worth about {a}, Rally about {b}. "
                    "Lower prices bought more units. Profit is never guaranteed.")

        return self._reply("crash" if p.shock else "compare", line("en"), line("hi"))

    def _budget(self) -> list[dict]:
        p = self.plan
        result = simulate(p.amount, p.budget, p.shock)

        def left(n: int, lang: str) -> str:
            if lang == "hi":
                return _money(abs(n), lang) + (" कम" if n < 0 else " शेष")
            return _money(abs(n), lang) + (" short" if n < 0 else " left")

        a, b = result["four"], result["five"]
        return self._reply(
            "budget",
            f"With {_money(p.budget, 'en')} after essentials and a {_money(p.amount, 'en')} monthly SIP, "
            f"four loan payments leave {left(a, 'en')}. With five, you have {left(b, 'en')}. "
            "This example starts each month afresh.",
            f"खर्च के बाद {_money(p.budget, 'hi')} और महीने की एस आई पी {_money(p.amount, 'hi')}। "
            f"चार किस्तों पर {left(a, 'hi')}। पाँच पर {left(b, 'hi')}। हर महीने का हिसाब अलग है।",
        )

    def _prompt(self) -> list[dict]:
        if self.plan.quiz == "risk":
            return self._reply("risk", "Does a monthly SIP guarantee a profit? Say yes or no.",
                               "क्या हर महीने एस आई पी करने से मुनाफ़ा पक्का है? हाँ या नहीं बोलिए।")
        return self._reply("units", "For the same money, if the unit price falls, do you get more units or fewer?",
                           "उतने ही पैसे में भाव गिरने पर ज़्यादा यूनिट मिलेंगी या कम?")

    def _guess(self, text: str) -> list[dict]:
        if self.plan.quiz == "risk":
            if text in ("no", "no it doesn't", "no, it doesn't", "no it does not", "no, it does not",
                        "not guaranteed", "no guarantee", "no, not guaranteed", "it is not guaranteed",
                        "नहीं", "नही", "नहीं है", "पक्का नहीं है", "nahi", "nahin", "nope"):
                self.plan = self.plan.model_copy(update={"quiz": "units"})
                return self._reply("correct",
                                   "Right. You can lose money. For the same money, if the unit price falls, "
                                   "do you get more units or fewer?",
                                   "सही। नुकसान हो सकता है। उतने ही पैसे में भाव गिरने पर ज़्यादा यूनिट मिलेंगी या कम?")
            if text in ("yes", "haan", "हां", "हाँ", "yes it does", "guaranteed"):
                return self._reply("retry",
                                   "Both examples can lose money after a fall. Is profit guaranteed? Try again.",
                                   "गिरावट के बाद दोनों में नुकसान हो सकता है। क्या मुनाफ़ा पक्का है? फिर बताइए।")
        elif self.plan.quiz == "units":
            if text in ("more", "more units", "i get more units", "i'll get more units", "you get more units",
                        "ज़्यादा", "ज्यादा", "अधिक", "zyada", "jyada", "ज़्यादा यूनिट", "ज्यादा यूनिट",
                        "ज़्यादा यूनिट मिलेंगी", "ज्यादा यूनिट मिलेंगी", "अधिक यूनिट"):
                self.plan = self.plan.model_copy(update={"quiz": None})
                return self._reply("complete", "Right. Lower prices buy more units. Their value can still fall. "
                                   "Practice complete. Say check budget, compare or stop.",
                                   "सही। कम भाव में ज़्यादा यूनिट मिलती हैं। फिर भी नुकसान हो सकता है। "
                                   "अभ्यास पूरा हुआ। बजट, तुलना या बंद करो बोलिए।")
            if text in ("less", "less units", "fewer", "fewer units", "कम", "कम यूनिट", "kam"):
                return self._reply("retry", "One thousand buys ten units at a hundred or twenty at fifty. "
                                   "When the price falls, more units or fewer?",
                                   "एक हज़ार में सौ के भाव पर दस यूनिट और पचास पर बीस। भाव गिरने पर ज़्यादा यूनिट या कम?")
        return self._prompt()

    def hear(self, text: str) -> list[dict]:
        if self.done:
            return []
        s = _clean(text)
        ml = self.lang == "ml"
        if ml:
            s = invest_ml.command(s)
        if s in ("exit quiz", "skip quiz", "end quiz", "सवाल छोड़ो", "क्विज़ छोड़ो"):
            self.plan = self.plan.model_copy(update={"quiz": None})
            return self._market()
        if _STOP.search(s) or (ml and invest_ml.STOP.search(s)):
            self.done = True
            self.plan = self.plan.model_copy(update={"quiz": None})
            return self._reply("stop", "Practice ended. No investment was made.", "अभ्यास बंद। कोई निवेश नहीं हुआ।")
        if _SECRET.search(s) or (ml and invest_ml.SECRET.search(s)):
            return self._reply("private", "Use fictional amounts only. Never share account details or codes.",
                               "काल्पनिक रकम ही बोलिए। खाते की जानकारी या गुप्त कोड न बताएं।")
        if not ml:
            s = _POLITE.sub("", s, count=1)
            if _HELP.fullmatch(s):
                return self._prompt() if self.plan.quiz else self.start()
            if _COMPARE.fullmatch(s):
                s = "compare"
            elif re.fullmatch(r"(?:check|show|tell|explain)(?: me)? (?:my |the )?(?:monthly )?budget(?: for me)?"
                              r"|(?:मेरा )?बजट (?:बताओ|बताइए|दिखाओ|चेक करो)|budget (?:batao|check karo)", s):
                s = "check budget"
            elif _ABOUT.fullmatch(s):
                s = "what is sip"
            elif s.startswith(("tell me what happens if ", "show me what happens if ")):
                s = s[8:]
        if _ADVICE.search(s) or (ml and invest_ml.ADVICE.search(s)):
            p = self.plan
            five = simulate(p.amount, p.budget, p.shock)["five"]
            return self._reply(
                "boundary",
                "I cannot choose a fund, predict returns or invest for you. "
                f"In the fictional example, a monthly SIP of {_money(p.amount, 'en')} and five loan payments "
                f"leave {_money(abs(five), 'en')} {'short' if five < 0 else 'over'}. The fund can still lose value.",
                "मैं फ़ंड नहीं चुन सकती, मुनाफ़ा नहीं बता सकती या निवेश नहीं कर सकती। "
                f"इस उदाहरण में {_money(p.amount, 'hi')} की एस आई पी और पाँच किस्तों के बाद "
                f"{_money(abs(five), 'hi')} {'कम हैं' if five < 0 else 'बचते हैं'}। फ़ंड में नुकसान भी हो सकता है।",
            )
        if s in ("quiz", "quiz me", "quizme", "ask me", "test me", "सवाल पूछो", "सवाल", "क्विज़", "क्विज", "टेस्ट लो"):
            self.plan = self.plan.model_copy(update={"quiz": "risk"})
            return self._prompt()
        if s in ("repeat", "again", "फिर से", "दोहराओ"):
            return self.nudge()
        if s in ("reset", "reset all", "start over", "शुरू से"):
            self.plan = Plan()
            return self.start()
        if self.plan.quiz and s not in ("compare", "तुलना करो", "check budget", "check my budget", "बजट"):
            if "?" in text:
                return self._prompt()
            return self._guess(s)
        self.plan = self.plan.model_copy(update={"quiz": None})
        if _CRASH.fullmatch(s) or re.fullmatch(rf"drop both by {_DROP}", s) or s in (
                "marketcrash", "crash the market", "crash it", "मार्केट क्रैश", "बाजार गिराओ"):
            self.plan = self.plan.model_copy(update={"shock": True})
            return self._market()
        if s in ("reset market", "restore", "recover", "undo crash", "undo the drop", "undo market crash",
                 "बाज़ार वापस", "बाजार वापस", "वापस"):
            self.plan = self.plan.model_copy(update={"shock": False})
            return self._market()
        if s in ("budget", "check my budget", "check budget", "check the budget", "checkbudget",
                 "show budget", "check my loan", "loan payments",
                 "five mondays", "बजट", "बजट बताओ", "बजट दिखाओ", "किस्त"):
            return self._budget()
        if s in ("compare", "compare funds", "compare both funds", "compare both", "compare the funds", "comparison",
                 "show me", "why", "why did dip win", "why are they different", "why is dip worth more",
                 "तुलना", "तुलना करो", "दोनों", "तुलना कीजिए", "दोनों की तुलना करो"):
            return self._market()
        if s in ("what is nav", "what's nav", "what is the nav", "nav", "n a v", "what is n a v", "explain nav",
                 "what are units", "एनएवी", "एन ए वी", "एनएवी क्या है", "एन ए वी क्या है", "nav क्या है"):
            return self._reply("nav", "Net asset value is the value of one fund unit. Divide the contribution by "
                               "the unit price. One thousand at a hundred buys ten units, at fifty it buys twenty.",
                               "एन ए वी यानी एक यूनिट का मूल्य। एक हज़ार रुपये में सौ के भाव पर दस यूनिट और पचास पर बीस।")
        if s in ("what is sip", "what is a sip", "sip", "s i p", "what is a mutual fund", "mutual fund", "explain sip",
                 "what's a sip", "what is s i p", "what is an s i p", "what is an sip", "how does a sip work",
                 "एसआईपी क्या है", "एस आई पी", "एस आई पी क्या है", "सिप क्या है", "sip क्या है", "sip kya hai",
                 "म्यूचुअल फंड क्या है", "म्यूचुअल फ़ंड क्या है"):
            return self._reply("sip", "A mutual fund pools money to invest in assets. A systematic investment plan "
                               "puts in a fixed sum regularly. Its value can fall. Say compare or market crash.",
                               "म्यूचुअल फ़ंड कई लोगों की रकम मिलाकर निवेश करता है। एस आई पी में तय रकम नियमित रूप से "
                               "लगती है। नुकसान भी हो सकता है। तुलना या गिरावट दिखाओ बोलिए।")
        if _RISK.search(s) or (ml and invest_ml.RISK.search(s)):
            return self._reply("risk_info", "A mutual fund can lose value. A regular investment does not guarantee "
                               "profit. Look at the scheme’s Riskometer and the date you need the money.",
                               "म्यूचुअल फ़ंड में नुकसान हो सकता है। नियमित निवेश से मुनाफ़ा पक्का नहीं है। "
                               "योजना का जोखिम स्तर और पैसे की ज़रूरत की तारीख देखिए।")
        change = _amount_command(s) if "?" not in text or s.startswith(("what if i ", "what happens if i ")) else None
        if not change and ml and "?" not in text:
            change = invest_ml.amount_command(s)
        if change:
            field, value = change
            self.plan = self.plan.model_copy(update={field: value})
            return self._budget() if field == "budget" else self._market()
        if parse_numbers(s) and not ml:
            return self._reply("clarify", "I kept your figures. Try “two thousand a month” or “budget six thousand”.",
                               "रकम नहीं बदली। बोलिए “हर महीने दो हज़ार” या “बजट छह हज़ार”।")
        return self._reply("clarify", "Try “compare the funds” or ask “what is a SIP?”",
                           "बोलिए “तुलना करो” या पूछिए “एस आई पी क्या है?”")

    def nudge(self) -> list[dict]:
        if self.done:
            return []
        if self.last_reply:
            return self._reply(*self.last_reply)
        if self.plan.quiz:
            return self._prompt()
        # A stateless text client may only have the plan, never an earlier transcript.
        return self._market()

    def abandon(self, reason: str) -> list[dict]:
        self.done = True
        return []
