"""The conversation, as a state machine in code.

consent -> explain (questions allowed) -> teach-back -> for each fact not yet right: ask (if unsaid),
re-explain with her own words and re-check with a fresh question, at most two rounds, then hand to a human
-> private extra-money question -> spoken consent -> sealed record.

The same Session runs in text mode, in the browser voice channel and on a phone call: a channel only turns
her speech into text for hear() and speaks the "say" events back.
"""

import re
import uuid

from app import lines
from app.answer import answer, fixed_answer, is_repeat_request, warm
from app.grade import Verdict, grade
from app.loan import FACTS, SAMPLE_LOAN, Loan
from app.numwords import english_words, hindi_words, rupees_hi
from app.record import Ledger

MAX_ROUNDS = 2
MAX_QUESTIONS = 3  # after this many questions Samjho gently moves on to the teach-back

_YES = re.compile(
    r"\b(haan|haa|han|ha|hanji|haanji|ji|jee|yes|yeah|yep|ok|okay|theek|thik|bilkul|sahmat|shuru|chalo|sure|agree|agreed|accept|absolutely|proceed|start|begin|go ahead)\b|हाँ|हां|जी|ठीक|सहमत|बिल्कुल|शुरू|चलो",
    re.IGNORECASE,
)
# "ना" as a word of its own: \b does not work after a Devanagari vowel sign, so look at the letters
# around it. The danda (U+0964, U+0965) ends a sentence and does not count as a letter.
_DEVA_LETTER = "[\u0900-\u0963\u0966-\u097F]"
_NO = re.compile(
    r"\b(nahi|nahin|nai|na|no|nope|mat|not)\b|नहीं|नही|"
    + f"(?<!{_DEVA_LETTER})ना(?!{_DEVA_LETTER})",
    re.IGNORECASE,
)
_QUESTION = re.compile(
    r"\?|\b(kyun|kyu|kyon|kaise|kitna|kitni|kitne|kab|kaun|kya|why|what|how|when|who)\b|क्यों|क्या|कैसे|कितना|कितने|कब|कौन",
    re.IGNORECASE,
)
_MOVE_ON = re.compile(
    r"\b(aage|next|nahi|nahin|no|samajh|samjh|theek|thik|ok|okay|bas|chalo|done)\b|आगे|नहीं|ठीक|समझ|बस",
    re.IGNORECASE,
)


# A yes-word that is negated is a no: "main sahmat nahi hoon" (I do not agree) was sealed as consent on a friend's
# test call (29 Nov), because "sahmat" came before "nahi" and the first word won. Up to two words may sit between
# the yes-word and its negation ("theek nahi laga", "haan, kisi ne nahi maanga" = no one asked).
# Only full negations here, never the short "na": "haan, shuru kijiye na" ("yes, do start, please") was read as a
# refusal on a friend's call (29 Nov) and the session ended before it began.
_NEGATION = r"(?:नहीं|नही|nahi|nahin|nai|not)"
# "na" after a request verb is a polite "please", not "no": kijiye na, bataiye na, karo na, chalo na.
_POLITE_NA = re.compile(
    r"((?:\S+(?:िए|िये|ीजिए|ो|ओ|ए|ये))|kijiye|kijie|bataiye|batao|karo|chalo|suno|boliye|bolo)[\s,]+(?:ना(?![ऀ-ॣ०-ॿ])|na\b)(?!\s*(?:बोल|kaho))",
    re.IGNORECASE,
)
_NEGATED_YES = re.compile(
    r"(?:सहमत|ठीक|मंज़ूर|मंजूर|राज़ी|राजी|स्वीकार|हाँ|हां|बिल्कुल|sahmat|theek|thik|agree|manzoor|razi|sweekar|swikar|accept|haan|okay|ok)"
    r"(?:[\s,.।]+\S+){0,2}?[\s,.।]+" + _NEGATION
    + r"|(?:don'?t|do not|not|never)\s+agree|disagree|(?:नहीं|नही|nahi)\s+(?:हूँ\s+|hoon\s+)?(?:सहमत|sahmat|agree)",
    re.IGNORECASE,
)


def yes_no(text: str) -> bool | None:
    """First clear yes or no wins: 'nahi, kisi ne nahi maanga' is no; 'haan, maanga tha' is yes.

    A negated yes-word ("sahmat nahi", "theek nahi", "don't agree") is always a no.
    """
    text = _POLITE_NA.sub(r"\1", text)
    if _NEGATED_YES.search(text):
        return False
    y, n = _YES.search(text), _NO.search(text)
    if y and n:
        return y.start() < n.start()
    if y:
        return True
    if n:
        return False
    return None


# "Say the numbers in English": many people who speak Hindi count in English. On a friend's test call (29 Nov) he
# asked "ye jo aapne bahut saare number bataye hain usko English mein bataiye, kyonki mere ko Hindi mein number nahi
# aate", then guessed 5,000 and 400 for Rs 48,410.
# The next friend (same night) never said "English"; she said "mujhe ye number kuch samajh mein nahi aa raha hai...
# maine ye number kuch nahi seekha". Saying the numbers make no sense switches too.
_ENGLISH_ASK = re.compile(
    r"english\s*(?:में|मे|mein|me|mai|main)|in english|इंग्लिश|अंग्रेज़ी|अंग्रेजी|angrezi|angreji|"
    r"(?:number|नंबर|नम्बर|गिनती|ginti)\S*\s+(?:\S+\s+){0,3}?(?:समझ|samajh|samjh)\S*\s+(?:\S+\s+){0,2}?(?:नहीं|nahi)|"
    r"(?:number|नंबर|नम्बर)\S*\s+(?:\S+\s+){0,2}?(?:नहीं|nahi)\s+(?:आते|aate|सीख|seekh)",
    re.IGNORECASE,
)

# She wants to stop: "aap yahan kyon aaya hai? mere samay barbaad karne ke liye? ab jaiye... main ab lender aadmi ke
# saath baat karunga" (friend's call, 29 Nov). Samjho went on quizzing her; now it apologises, stops and books a person.
# Only a request aimed at Samjho stops the call. The first version ended calls on "बेटा परेशान मत करो, मम्मी फ़ोन पर
# बात कर रही है" (said to her son), "Don't hang up, I'm getting my glasses", "मुझे किसी और से बात नहीं करनी, आप ही
# बताइए" and "...ab phone rakhti hoon" after a clear yes (simulator and code audit, 30 Nov).
_STOP_ASK = re.compile(
    r"(?:अब|आप)\s+(?:ना\s+)?जाइए|ab (?:na )?jaiye|aap (?:na )?jaiye|"
    r"(?:समय\s+बर्बाद|time\s+(?:waste|barbaad)|samay\s+barbaad)(?!\s+(?:\S+\s+)?(?:nahi|nahin|mat|नहीं|मत))|"
    # "baat nahi karni" only when it is about Samjho
    r"(?:आपसे|आप\s+से|aapse|aap\s+se|अब|ab|robot|machine|मशीन)\s+(?:\S+\s+){0,2}?(?:बात\s+नहीं\s+कर(?:नी|ना)|baat\s+nahi\s+kar(?:ni|na))|"
    # imperative only: "phone rakhiye", not her own "phone rakhti hoon" or "phone mat rakhiye"
    r"(?:फ़ोन|फोन|phone)\s+(?:रखिए|रखो|रख\s+दीजिए|रख\s+दो|rakhiye|rakho|rakh\s+do|rakh\s+dijiye)|"
    r"(?:ये|यह|सब|बस|call|phone|फ़ोन|फोन|ye|yeh|sab|bas)\s+(?:बंद\s+करो|band\s+karo|बंद\s+कीजिए|band\s+kijiye)|"
    r"^\W*(?:बस\s+करो|bas\s+karo|बंद\s+कीजिए|band\s+kijiye)|"
    r"(?:लेंडर|lender)\S*\s+(?:\S+\s+){0,3}?(?:बात\s+करूँग|baat\s+karung)(?!\S*\s+(?:\S+\s+)?(?:baad|बाद))|"
    # asking for a person: "ek asli insaan ko bhejiye... na ki ek robot" (second round, 30 Nov)
    r"इंसान\s+(?:को\s+)?(?:भेज|ला(?:इए|ओ|ना))|insaan\s+(?:ko\s+)?(?:bhej|la(?:o|iye|ao|aiye|ana)\b)|"
    r"(?:किसी\s+)?इंसान\s+से\s+बात|insaan\s+se\s+baat|"
    r"(?:talk|speak)\s+(?:to|with)\s+(?:a\s+)?(?:real\s+)?(?:person|human)|(?:want|need|send)\s+(?:me\s+)?(?:a\s+)?real\s+(?:person|human)|"
    r"(?:talk|speak)\s+(?:to|with)\s+(?:someone|somebody)\s+(?:from|at)\s+(?:the\s+)?(?:bank|lender|office|company)|"
    # "aap yahan se nikaliye aur mere ko pareshan na kijiye... phone kaatiye bhai" (same call)
    r"फ़ोन\s+काट|फोन\s+काट|phone\s+(?:kaat|cut)|(?<!n't )(?<!not )(?<!never )hang\s+up|निकलिए|nikaliye|"
    r"(?:मुझे|मेरे\s+को|mujhe|mere\s+ko)\s+परेशान\s+(?:ना|मत)\s+क|(?:mujhe|mere\s+ko)\s+pareshan\s+(?:na|mat)\s+k|"
    r"^\W*stop\b|please stop|call\s+(?:me\s+)?(?:back\s+)?later|baad\s+mein\s+(?:phone|call)\s+kar|बाद\s+में\s+(?:फ़ोन|फोन|कॉल)\s+कर|"
    r"don'?t\s+want\s+to\s+talk",
    re.IGNORECASE,
)
# "...aap hi bataiye", "par mujhe sunna hai", "jaldi bataiye": she wants Samjho to go on, whatever else she says.
_KEEP_GOING = re.compile(
    r"आप\s+(?:ही\s+)?(?:बताइए|बताओ|समझाइए)|aap\s+(?:hi\s+)?(?:bataiye|batao|samjhaiye|samjhao)|जल्दी\s+बताइए|jaldi\s+bataiye|"
    r"सुनना\s+है|sunna\s+hai|(?:go|keep)\s+(?:on|going)|please continue|don'?t hang up|do not hang up",
    re.IGNORECASE,
)

# Telling of a threat, a promise or a demand for money is a yes to the private question, even without "haan".
_REPORT = re.compile(
    r"धमका|धमकी|वादा|पैसे\s+माँग|पैसे\s+मांग|रिश्वत|कमीशन|dhamka|dhamki|vaada|wada|paise\s+maang|rishwat|commission|"
    r"threat|promis|bribe|asked\s+(?:me\s+)?for\s+money",
    re.IGNORECASE,
)

# "आप बताइए, मेरे से गिनती नहीं होती, बहुत मुश्किल है" (friend 1, 29 Nov): she cannot, and says so. Answered kindly,
# not with the same line and question again.
_CANT = re.compile(
    r"पता नहीं|नहीं पता|मालूम नहीं|नहीं मालूम|याद नहीं|गिनती नहीं|मुश्किल|आप (?:ही )?बताइए|आप (?:ही )?बताओ|"
    r"pata nahi|nahi pata|maloom nahi|yaad nahi|ginti nahi|mushkil|aap (?:hi )?bataiye|aap (?:hi )?batao|"
    r"don'?t know|do not know|no idea|not sure|too hard|difficult|can'?t (?:count|remember|calculate)|you tell me",
    re.IGNORECASE,
)
# "यह बहुत गंदा loan है", "ये थोड़ा ज़्यादा नहीं है" (friend 1, 29 Nov): she is upset; say that her point is heard.
_UPSET = re.compile(
    r"गंदा|बेकार|खराब|ख़राब|धोखा|बकवास|ज़्यादा नहीं है|ज्यादा नहीं है|ganda|bekaar|kharab|dhokha|bakwas|"
    r"scam|fraud|unfair|rip.?off|too (?:much|high|expensive)",
    re.IGNORECASE,
)
# "...वादा किया कि मेरे को एक PlayStation 5 दिया जाएगा loan के बदले। क्या मेरे को मिलेगा?" (friend 1, 29 Nov)
_GIFT = re.compile(r"playstation|तोहफ़|तोहफा|इनाम|gift|prize|inaam|tohfa|फ्री|free|मिलेगा|milega|will i get", re.IGNORECASE)
_THREAT = re.compile(r"धमका|धमकी|डरा|dhamka|dhamki|daraya|threat", re.IGNORECASE)

MAX_REPEATS = 2  # after this many "say it again" requests, go fact by fact instead of the long explanation again
MAX_TEACHBACK_HELP = 2


def _joined(*parts: dict) -> dict:
    """One line from several, so a warm opener and its sentence are spoken and logged together."""
    return {"hi": "".join(p["hi"] for p in parts), "en": "".join(p["en"] for p in parts)}


# "\b" never matches after the last vowel sign of "नहीं", so "नहीं अभी नहीं" did not count as starting with no.
_DECLINE_START = re.compile(r"^\W*(?:(?:nahi|nahin|nai|na|no|nope)\b|(?:नहीं|नही|ना)(?![ऀ-ॣ०-ॿ]))", re.IGNORECASE)

# Idioms with "nahi" in them that are not a no: "koi baat nahi", "koi dikkat nahi", "kyun nahi", "no problem".
# "haan, koi problem nahi, shuru kijiye" ended a session as not started (code audit, 30 Nov).
_NOT_A_NO = re.compile(
    r"(?:koi|कोई)\s+(?:baat|dikkat|problem|pareshani|takleef|sawal|बात|दिक्कत|परेशानी|तकलीफ़?|सवाल|प्रॉब्लम)\s+"
    r"(?:nahi|nahin|नहीं|नही)(?:\s+(?:hai|है))?|(?:kyun|kyon|क्यों)\s+(?:nahi|nahin|नहीं)|no problem|why not",
    re.IGNORECASE,
)
# "ji nahi" is a polite no; "ji" alone is in _YES and the first word used to win.
_JI_NAHI = re.compile(r"\b(?:ji|jee)\s+(?:nahi|nahin|na)\b|जी\s+(?:नहीं|नही|ना)", re.IGNORECASE)
# A clear refusal wins over any yes before it: "haan sab samajh liya, par ye loan nahi lena".
_REFUSE = re.compile(
    r"(?:don'?t|do not|won'?t|will not)\s+(?:want|take|need)|not\s+(?:take|taking|want)|"
    r"(?:nahi|nahin)\s+(?:chahiye|lena|leni|lungi|lunga)|(?:नहीं|नही)\s+(?:चाहिए|लेना|लेनी|लूँगी|लूंगी|लूँगा)",
    re.IGNORECASE,
)
# She wants time or to ask someone: never a yes, whatever else she says.
_DEFER = re.compile(
    r"pooch\s*(?:ke|kar|na|ni)|पूछ\s*(?:के|कर)|पूछना|soch\s*(?:ke|kar|na|ne)|सोच\s*(?:के|कर)|सोचना|सोचने|"
    r"baad mein bata|बाद में बता|kal bata|कल बता|(?:time|samay|टाइम|समय)\s+chahiye|(?:टाइम|समय)\s+चाहिए|"
    r"think about|let me think|need time|ask my|talk to my|discuss",
    re.IGNORECASE,
)
# A yes that someone else is putting in her mouth: "haan bol do madam", "pati keh rahe hain haan bol do".
_COACHED = re.compile(
    r"(?:haan|हाँ|हां|yes)\s+(?:\S+\s+){0,2}?(?:bol|keh|kah|बोल|कह)\s*(?:do|dijiye|दो|दीजिए)|"
    r"(?:keh|kah|कह)\s+rahe\s+hain\s+(?:ki\s+)?haan|कह\s+रहे\s+हैं\s+(?:कि\s+)?(?:हाँ|हां)|"
    r"told me to say|asking me to say|says? to say yes|just say yes|say yes madam|"
    r"मैं\s+बताता\s+हूँ|main\s+batata\s+hoon|इसके\s+हाथ|iske\s+haath|इसको\s+(?:\S+\s+){0,2}?मिल|isko\s+(?:\S+\s+){0,2}?mil",
    re.IGNORECASE,
)
# A tired or forced yes: "chalo chhodo, sahmat hoon", "majboori hai, haan", "whatever, just finish it".
_RESIGNED = re.compile(
    r"chhodo|छोड़ो|jaane do|जाने दो|whatever|majboori|मजबूरी|मज़बूरी|no choice|koi chara nahi|कोई चारा नहीं|"
    r"kya kar sakte|क्या कर सकते|just finish|jaldi khatam|tired|थक गई|थक गयी|bas kar do|kar do bas|ab bas",
    re.IGNORECASE,
)
# A yes with a condition attached is not yet a yes: "haan theek hai lekin..."
_CONDITION = re.compile(r"\b(?:lekin|par|magar|but|if|agar)\b|लेकिन|मगर|अगर|(?<![\u0900-\u0963\u0966-\u097F])पर(?![\u0900-\u0963\u0966-\u097F])", re.IGNORECASE)
# She cannot pay, said as a statement ("itna har hafte nahi bhar paungi"). "Agar nahi bhar payi to?" is a question
# about missing a payment and gets that answer instead.
_AFFORD = re.compile(
    r"(?:नहीं|नही|nahi|nahin|na)\s+(?:भर|bhar|chuka|चुका)\s*(?:पा|pa)|(?:भर|चुका)\s*नहीं\s*पा|(?:bhar|chuka)\s*nahi\s*pa|"
    r"मुश्किल\s+से\s+(?:भर|चुका|दे)|mushkil\s+se\s+(?:bhar|chuka|de)|"
    r"(?:bharna|chukana)\s+(?:\S+\s+){0,3}?mushkil|(?:भरना|चुकाना)\s+(?:\S+\s+){0,3}?मुश्किल|"
    r"(?:पहले\s+से|pehle\s+se|already)\s+(?:\S+\s+){0,3}?(?:loan|लोन|कर्ज़|कर्ज|karz|karza)|"
    r"can'?t\s+(?:afford|pay)|cannot\s+(?:afford|pay)|(?:won'?t|will not)\s+be\s+able\s+to\s+pay|"
    r"too\s+(?:much|high)\s+(?:for me|every week|each week|to pay)|गिरवी|girvi",
    re.IGNORECASE,
)
_IF = re.compile(r"\b(?:agar|if)\b|अगर", re.IGNORECASE)
# "Not now, call later", "abhi time nahi hai": at the start, a later call, not a refusal of the loan.
_LATER = re.compile(
    r"बाद\s+में\s+(?:फ़ोन|फोन|बात|कॉल)|baad\s+mein\s+(?:phone|baat|call)|(?:abhi|अभी)\s+(?:time|samay|टाइम|समय)\s+(?:nahi|नहीं)|"
    r"busy|फ़ुर्सत नहीं|फुर्सत नहीं|call\s+(?:me\s+)?(?:back\s+)?later|not now|अभी\s+नहीं|abhi\s+nahi",
    re.IGNORECASE,
)
# A full no anywhere, with "mat" (do not). Used to keep a yes and a no in one answer from deciding anything.
# "मत" needs its own word: "सहमत" (agree) ends in it.
_FULL_NO = re.compile(r"\b(?:nahi|nahin|nai|no|nope|not|mat)\b|नहीं|नही|(?<![\u0900-\u0963\u0966-\u097F])मत(?![\u0900-\u0963\u0966-\u097F])", re.IGNORECASE)

MAX_UNCLEAR = 3  # the same question this many times with no usable answer ends kindly, never in a loop



def _english_number_map(loan: Loan) -> list[tuple[str, str]]:
    """Hindi number words for each of the loan's amounts and their English words, longest first.

    Samjho's lines build every amount from the loan with rupees_hi, so swapping these exact strings is enough.
    """
    values = {loan.sanctioned, loan.processing_fee, loan.insurance, loan.deductions, loan.cash_in_hand,
              loan.instalment, loan.instalments, loan.total_repayable, loan.total_repayable - loan.sanctioned}
    pairs = []
    for v in values:
        pairs.append((rupees_hi(v), f"{english_words(v)} rupees"))
        pairs.append((hindi_words(v), english_words(v)))
    return sorted(pairs, key=lambda p: len(p[0]), reverse=True)


def consent_answer(text: str) -> bool | None:
    """Yes or no to starting or to the loan, read more carefully than other answers.

    A question or a long confused sentence is never a decline: on a friend's test call (29 Nov) "maine kuch nahi
    bola, aap bolo kya bol rahe the" ("I said nothing, what were you saying?") ended the session as "not started".
    A no counts only when the answer starts with it or is short; anything else is asked again.
    """
    t = _NOT_A_NO.sub(" ", _POLITE_NA.sub(r"\1", text))
    if _JI_NAHI.search(t) or (_REFUSE.search(t) and not t.rstrip().endswith("?")):
        return False
    negated = _NEGATED_YES.search(t)
    if negated:  # "main sahmat nahi hoon, scam lagta hai": a no, however long
        # unless she corrects herself after it: "हाँ... नहीं... मतलब हाँ, सहमत हूँ" is asked again
        return None if _YES.search(t, negated.end()) else False
    if _QUESTION.search(t):
        return None
    if _YES.search(t) and _FULL_NO.search(t):
        return None  # "हाँ... नहीं... मतलब हाँ", "No no, I agree": ask again, never decide on a guess
    answer = yes_no(t)
    if answer is False and not (_DECLINE_START.search(t) or len(t.split()) <= 4):
        return None
    return answer


class Session:
    def __init__(self, loan: Loan = SAMPLE_LOAN, lang: str = "hi", recording: bool = False) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.loan = loan
        self.lang = lang if lang in ("hi", "en") else "hi"
        self.recording = recording  # said aloud in the intro, and logged
        self.state = "consent"
        self.verdicts: dict[str, Verdict] = {f: Verdict(f, "grey") for f in FACTS}
        self.rounds = {f: 0 for f in FACTS}
        self.first_answer: dict[str, str] = {}  # status of her first answer about each fact, before any repair
        self.asked: set[str] = set()
        self.target: str | None = None
        self.questions: list[str] = []
        self.questions_asked = 0
        self.extra_money_reported: bool | None = None
        self.consent: str | None = None
        self.ledger = Ledger()
        self._out: list[dict] = []
        self.numbers_in_english = False  # she asked to hear amounts in English; Samjho keeps speaking Hindi
        self.repeats = 0  # "say it again" requests during the explanation
        self.teachback_help = 0  # questions or repeat requests answered at the teach-back
        self.praised = 0  # rotates the words of praise
        self._soften: dict | None = None  # a kind opener for the next re-explanation
        self.unclear = 0  # unusable answers in a row in this state
        self.consent_rechecked = False  # a tired or conditional yes is asked again once
        self.coached = 0  # times someone else seemed to answer for her at the consent
        self._english_numbers = _english_number_map(loan)

    # ---- events -------------------------------------------------------------------------------
    def _say(self, line: dict) -> None:
        self.ledger.append("said", hi=line["hi"], en=line["en"])
        text = line[self.lang]
        if self.numbers_in_english and self.lang == "hi":
            for hindi, english in self._english_numbers:
                text = text.replace(hindi, english)
        self._out.append({"type": "say", "text": text, "hi": line["hi"], "en": line["en"]})

    def _state(self, name: str) -> None:
        self.state = name
        self.unclear = 0
        self._out.append({"type": "state", "state": name})

    def _fact(self, v: Verdict) -> None:
        # Whole rupee amounts are stored as integers, so the record's JSON is byte-identical whether Python or a
        # browser writes it, and the downloaded record still verifies against its seal.
        if isinstance(v.said, float) and v.said.is_integer():
            v = Verdict(v.fact, v.status, int(v.said), v.quote, v.reason)
        self.verdicts[v.fact] = v
        if v.status in ("green", "amber", "red", "grey") and v.fact not in self.first_answer:
            self.first_answer[v.fact] = v.status
        self.ledger.append("verdict", fact=v.fact, status=v.status, said=v.said, quote=v.quote, reason=v.reason)
        self._out.append(
            {
                "type": "fact",
                "fact": v.fact,
                "status": v.status,
                "said": v.said,
                "quote": v.quote,
                "reason": v.reason,
                "round": self.rounds[v.fact],
            }
        )

    def _case(self, kind: str, detail: str) -> None:
        self.ledger.append("case", case=kind, detail=detail)
        self._out.append({"type": "case", "case": kind, "detail": detail})

    def _flush(self) -> list[dict]:
        out, self._out = self._out, []
        return out

    # ---- public API ---------------------------------------------------------------------------
    @property
    def done(self) -> bool:
        return self.state == "done"

    def start(self) -> list[dict]:
        self.ledger.append("session_start", loan_id=self.loan.loan_id, lang=self.lang, recording=self.recording)
        warm()
        self._state("consent")
        self._say(lines.intro(self.recording))
        return self._flush()

    def nudge(self) -> list[dict]:
        """She has been silent for a while after Samjho spoke: ask again, gently, for what this step needs."""
        if self.done:
            return []
        self.ledger.append("nudged", state=self.state)
        self._say(lines.still_there(self.state))
        return self._flush()

    def hear(self, text: str) -> list[dict]:
        text = (text or "").strip()
        if self.done:
            return []
        self.ledger.append("heard", text=text, state=self.state, target=self.target)
        self._out.append({"type": "heard", "text": text})
        if not text:
            self._say(lines.didnt_catch())
            return self._flush()
        if self._wants_to_stop(text):
            self.consent = "stopped"
            self._case("CALLBACK", "she asked to stop; a person from the lender should call her and answer her questions")
            self._say(lines.stopped_for_callback())
            self._finish()
            return self._flush()
        if self.lang == "hi" and not self.numbers_in_english and _ENGLISH_ASK.search(text):
            self._switch_numbers_to_english()
            return self._flush()
        handler = getattr(self, f"_on_{self.state}")
        handler(text)
        return self._flush()

    def _wants_to_stop(self, text: str) -> bool:
        if self.state == "consent" or not _STOP_ASK.search(text) or _KEEP_GOING.search(text):
            return False
        # A clear answer to the final question beats the goodbye around it: "haan main sahmat hoon, ab phone rakhti hoon".
        return not (self.state == "final_consent" and consent_answer(text) is not None)

    def abandon(self, reason: str) -> list[dict]:
        """The line dropped or timed out before the end: seal what there is, and hand her to a person.

        Without this a report of a bribe made before the drop was lost with the call (field review, 30 Nov).
        """
        if self.done:
            return []
        self.ledger.append("abandoned", reason=reason, state=self.state)
        self._case("CALLBACK", f"the call ended before the end ({reason}); a person should call her back")
        self.consent = "incomplete"
        self._finish()
        return self._flush()

    def _switch_numbers_to_english(self) -> None:
        """From now on every amount is spoken in English inside the Hindi lines, and the loan is explained again."""
        self.numbers_in_english = True
        self.ledger.append("numbers_in_english")
        self._say(lines.numbers_in_english_ok())
        if self.state == "consent":
            self._say(lines.ask_to_start_again())
            return
        explain = lines.explain(self.loan)
        if self.state == "explain":
            for line in explain:
                self._say(line)
            return
        for line in explain[:-1]:  # the last explain line invites questions; here we go back to the question
            self._say(line)
        if self.state == "teachback":
            self._say(lines.teachback())
        elif self.state == "check" and self.target:
            asked = lines.RECHECK if self.rounds[self.target] else lines.PROBE
            self._say(asked[self.target])
        elif self.state == "private":
            self._say(lines.private_check())
        elif self.state == "final_consent":
            self._say(lines.consent())

    # ---- states -------------------------------------------------------------------------------
    def _on_consent(self, text: str) -> None:
        if _LATER.search(text):
            # "नहीं अभी नहीं, बाद में बात करते हैं", "abhi time nahi hai, baad mein phone karna": call again later.
            self.consent = "later"
            self._case("CALLBACK", "she asked to be called at another time")
            self._say(lines.call_later())
            self._finish()
            return
        answer = consent_answer(text)
        if answer is None and _QUESTION.search(text) and yes_no(_NOT_A_NO.sub(" ", text)) is True:
            answer = True  # "haan bolo, kya hai?": a yes to hearing it, and the explanation is the answer
        if answer is None:
            self._unclear(lines.ask_to_start_again())
        elif answer:
            self._state("explain")
            for line in lines.explain(self.loan):
                self._say(line)
        else:
            self.consent = "not_started"
            self._say(lines.not_started())
            self._finish()

    def _on_explain(self, text: str) -> None:
        fixed = fixed_answer(text, self.loan)
        if fixed is None and _MOVE_ON.search(text) and not _QUESTION.search(text):
            self._to_teachback()
            return
        repeat = is_repeat_request(text)
        if repeat:
            self.repeats += 1
            if self.repeats > MAX_REPEATS:
                # Friend 1 asked three times and heard the same long paragraph three times (29 Nov): it was not
                # landing. Small questions one at a time are the explanation in pieces.
                self.ledger.append("one_by_one")
                self._say(lines.one_by_one())
                self._state("check")
                self._next()
                return
        line, source = (fixed, "fixed") if fixed else answer(text, self.loan)
        # "Say it again" is not a question used up: a friend asked twice to hear it again and was moved on to the
        # teach-back anyway ("you moved on before I could even explain", 30 Nov).
        if not repeat:
            self.questions_asked += 1
        if line:
            self.ledger.append("answered", question=text, source=source)
            if _UPSET.search(text):
                line = _joined(lines.i_hear_you(), line)
            elif not repeat:
                line = _joined(lines.good_question(self.questions_asked - 1), line)
            self._say(line)
        elif _QUESTION.search(text):
            self.questions.append(text)
            self.ledger.append("question_for_lender", text=text)
            self._say(lines.noted_for_lender())
        else:
            self._to_teachback()  # a statement, not a question: carry on
            return
        if self.questions_asked >= MAX_QUESTIONS:
            self._say(lines.move_on())
            self._to_teachback()
        else:
            self._say(lines.ask_more())

    def _to_teachback(self) -> None:
        self._state("teachback")
        self._say(lines.teachback())

    def _on_teachback(self, text: str) -> None:
        graded = grade(text, self.loan)
        no_answer = all(v.status == "grey" for v in graded.values())
        asking = is_repeat_request(text) or (_QUESTION.search(text) and not _CANT.search(text))
        if no_answer and asking and self.teachback_help < MAX_TEACHBACK_HELP:
            # "repeat करने बोला, ये क्या चल रहा है?" (friend 1, 29 Nov) was graded as an answer with nothing right, and
            # he was moved on before he could say it back: "मैं आपको sentence से समझा भी नहीं पाया".
            self.teachback_help += 1
            line, source = answer(text, self.loan)
            if line:
                self.ledger.append("answered", question=text, source=source)
                self._say(line)
            else:
                self.questions.append(text)
                self.ledger.append("question_for_lender", text=text)
                self._say(lines.noted_for_lender())
            self._say(lines.teachback_again())
            return
        for fact, v in graded.items():
            self._fact(v)
        right = sum(1 for v in self.verdicts.values() if v.status == "green")
        self._say(lines.praise(right, len(FACTS)))
        self._state("check")
        self._next()

    def _on_check(self, text: str) -> None:
        graded = grade(text, self.loan, self.target)
        # A question instead of an answer gets answered, then Samjho asks its own question again. On a friend's call
        # (29 Nov) "ye bima kya hota hai? bima kitna hai?" during the check was only graded, and she gave up.
        if _QUESTION.search(text) and not _CANT.search(text) and all(v.status == "grey" for v in graded.values()):
            fixed = fixed_answer(text, self.loan)
            if fixed:
                self.ledger.append("answered", question=text, source="fixed")
                self._say(fixed)
            else:
                self.questions.append(text)
                self.ledger.append("question_for_lender", text=text)
                self._say(lines.noted_for_lender())
            if self.target:
                asked = lines.RECHECK if self.rounds[self.target] else lines.PROBE
                self._say(asked[self.target])
            return
        if self.target and _CANT.search(text) and graded.get(self.target, Verdict(self.target, "grey")).status == "grey":
            self._soften = lines.no_pressure()
        for fact, v in graded.items():
            # A fact already handed to the lender for a callback stays closed; grading it again would
            # announce the same callback twice (seen on the first real call).
            if fact == self.target or self.verdicts[fact].status not in ("green", "unclear"):
                self._fact(v)
        if self.target and self.verdicts[self.target].status == "green":
            self._say(lines.well_done(self.praised))
            self.praised += 1
        self._next()

    def _next(self) -> None:
        for fact in FACTS:
            v = self.verdicts[fact]
            if v.status in ("green", "unclear"):
                continue
            if v.status == "grey" and fact not in self.asked:
                self.asked.add(fact)
                self.target = fact
                self._say(lines.PROBE[fact])
                return
            if self.rounds[fact] < MAX_ROUNDS:
                if self._soften:
                    opener = self._soften
                elif v.status == "amber":
                    opener = lines.almost()
                elif self.rounds[fact]:
                    opener = lines.once_more()
                else:
                    opener = None
                self._soften = None
                self.rounds[fact] += 1
                self.target = fact
                repair = lines.repair(self.loan, fact, v.quote, v.reason)
                self._say(_joined(opener, repair) if opener else repair)
                self._say(lines.RECHECK[fact])
                return
            self._fact(Verdict(fact, "unclear", v.said, v.quote, "still not clear after two explanations"))
            label_hi, label_en = lines.FACT_LABEL[fact]
            self._case("CALLBACK", f"explain {label_en} again by phone")
            self._say(lines.unclear(label_hi, label_en))
        self.target = None
        self._state("private")
        self._say(lines.private_check())

    def _on_private(self, text: str) -> None:
        answer = yes_no(text)
        if _REPORT.search(text) and not _NEGATED_YES.search(text) and not (answer is False and len(text.split()) <= 6):
            answer = True  # "mere ko dhamkaya ja raha tha aur vaada kiya ki..." is a report, not a "didn't catch"
        if answer is None:
            self._unclear(lines.didnt_catch())
            return
        self.extra_money_reported = answer
        if answer:
            self._case("HOLD_REVIEW", "borrower reported a demand for extra money or a different promise")
            self._say(lines.private_yes())
            if _THREAT.search(text):
                self._say(lines.threat_is_wrong())
            if _GIFT.search(text):
                self._say(lines.no_gifts())
        else:
            self._say(lines.private_no())
        self._to_final_consent()

    def _to_final_consent(self) -> None:
        self._state("final_consent")
        self._say(lines.consent())

    def _on_final_consent(self, text: str) -> None:
        t = _NOT_A_NO.sub(" ", text)
        if _DEFER.search(t) and not _REFUSE.search(t):
            # "हाँ ठीक है लेकिन मेरे पति से पूछना पड़ेगा", "let me think about it": recorded as wanting time.
            self._case("CALLBACK", "she wants time to think or to talk to her family first")
            self._decide("deferred", text, lines.deferred())
            return
        if _AFFORD.search(t) and not _IF.search(t):
            # "सहमत हूँ लेकिन ये किस्त बहुत ज़्यादा है, मैं भर नहीं पाऊँगी" was sealed (simulator, 30 Nov).
            self._case("AFFORDABILITY_REVIEW", "she said she may not be able to pay the instalment")
            self._decide("deferred", text, lines.affordability_hold())
            return
        agreed = consent_answer(text)
        if agreed is None and (_QUESTION.search(text) or is_repeat_request(text)):
            # On the Hindi retest (30 Nov) "हाँ... सहमत हूँ लेकिन एक और बार बताओगे?" and "इससे अच्छा कोई loan होगा
            # क्या?" both got "sorry, I did not understand", and the third answer was a tired "चलो छोड़ो... सहमत हूँ".
            # Consent must never be what is left after her questions go unanswered: answer, then ask again.
            line, source = answer(text, self.loan)
            if line:
                self.ledger.append("answered", question=text, source=source)
            else:
                self.questions.append(text)
                self.ledger.append("question_for_lender", text=text)
                line = lines.noted_for_lender()
            self._say(_joined(lines.i_hear_you(), line) if _UPSET.search(text) else line)
            self._say(lines.consent_again())
            return
        if agreed is None:
            self._unclear(lines.didnt_catch())
            return
        if not agreed:
            self._decide("declined", text, lines.declined())
            return
        if _COACHED.search(text):
            self.coached += 1
            self.ledger.append("coached", words=text)
            if self.coached == 1:
                self._say(lines.own_words_consent())
            else:
                self._case("CALLBACK", "someone else seemed to answer for her at the consent; talk to her on her own")
                self._decide("not_given", text, lines.coached_exit())
            return
        if _RESIGNED.search(text) or _CONDITION.search(text) or _UPSET.search(text):
            # "चलो छोड़ो जाने दो। सहमत हूँ" was sealed on the Hindi retest (30 Nov). A tired, forced or conditional yes is
            # asked once more with "no is fine too"; if it comes back the same, nothing is sealed.
            if not self.consent_rechecked:
                self.consent_rechecked = True
                self.ledger.append("consent_rechecked", words=text)
                self._say(lines.free_to_say_no())
            else:
                self._case("CALLBACK", "she agreed only reluctantly or with a condition; a person should talk to her")
                self._decide("not_given", text, lines.not_sure_yet())
            return
        self._decide("given", text, lines.sealed(bool(self.questions)))

    def _decide(self, value: str, words: str, line: dict) -> None:
        self.consent = value
        self.ledger.append("consent", value=value, words=words)
        self._say(line)
        self._finish()

    def _unclear(self, again: dict) -> None:
        """A reply Samjho cannot use: ask again, but never forever. Each state has a kind way out."""
        self.unclear += 1
        if self.unclear < MAX_UNCLEAR:
            self._say(again)
            return
        if self.state == "consent":
            self._case("CALLBACK", "could not understand her at the start; call again at a better time")
            self.consent = "not_started"
            self._say(lines.unclear_exit())
            self._finish()
        elif self.state == "final_consent":
            self._case("CALLBACK", "her final answer was not clear; a person should ask her")
            self._decide("not_given", "", lines.unclear_exit())
        elif self.state == "private":
            self._case("CALLBACK", "the private question was not answered clearly; ask her when she is alone")
            self._to_final_consent()
        else:
            self._say(again)

    def _finish(self) -> None:
        self._state("done")
        # The summary goes into the chain too, so the score and the facts are sealed, not only the log.
        self.ledger.append("summary", **self.summary())
        self.ledger.append("session_end")
        self._out.append({"type": "record", "record": self.record()})

    # ---- the sealed record -------------------------------------------------------------------
    def record(self) -> dict:
        return {**self.summary(), "entries": self.ledger.entries, "seal_sha256": self.ledger.head}

    def summary(self) -> dict:
        return {
            "session_id": self.id,
            "loan_id": self.loan.loan_id,
            "language": self.lang,
            "facts": {
                f: {
                    "status": v.status,
                    "said": v.said,
                    "her_words": v.quote,
                    "explained_again": self.rounds[f],
                }
                for f, v in self.verdicts.items()
            },
            "understood_all": all(v.status == "green" for v in self.verdicts.values()),
            # The measurable result of one session: what she got right on her own first answer, and at the end.
            "right_first_answer": sum(1 for f in FACTS if self.first_answer.get(f) == "green"),
            "right_after_samjho": sum(1 for v in self.verdicts.values() if v.status == "green"),
            "first_answer": {f: self.first_answer.get(f, "not asked") for f in FACTS},
            "extra_money_reported": self.extra_money_reported,
            "questions_for_lender": self.questions,
            "consent": self.consent,
        }
