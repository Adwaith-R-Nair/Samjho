"""Recognise missing charges and catch-up terms even without spoken punctuation."""
import re

# A fine needs financial context. "I'm fine" and "the fee is fine" are not charges.
_COST = re.compile(
    r"\b(?:bounc(?:e|ed|ing)|penalt(?:y|ies)|penal interest|grace period|late fees?|"
    r"late (?:payment )?(?:charges?|costs?)|overdue (?:charges?|interest)|"
    r"(?:a|the|any|what|how much|pay|charged|kitna|kya) fines?|fines? (?:for|on|if|lagega|kitna)|"
    r"ju?rma+na|zurman[ae]|dand|vilamb shulk)\b|"
    r"बाउंस|बाउन्स|जुर्मान|जुर्माने|विलंब शुल्क|देर(?:ी)? का शुल्क|दंड ब्याज|पेनल्टी|ग्रेस पीरियड",
    re.IGNORECASE,
)
_DELAY = re.compile(
    r"\b(?:late|delay(?:ed)?|overdue|arrears|default(?:ed)?|past due|fall behind|"
    r"miss(?:ed|ing)?|skip(?:ped|ping)?|ch{1,2}[ou]+t\w*|chook\w*|chuk gay\w*|"
    r"reh ga\w*|rah ga\w*|der(?:i)?|nahin? (?:bhar\w*|pay|de|chuka\w*)|short(?:fall)?|kam pa[dr]\w*)\b|"
    r"\bafter (?:the |my )?due date\b|\btakes? [^?.!]{1,28}\b(?:days?|weeks?)\b.{0,40}"
    r"\b(?:reach|clear|arrive|settle)\b|"
    r"छूट|छुट|चूक|रह ग[ईएय]|देरी|देर से|लेट|कम पड़|कम पड|नहीं (?:भर|दे |चुका)",
    re.IGNORECASE,
)
_TERM = re.compile(
    r"\b(?:fines?|fees?|charges?|interest|extra|costs?|more|add|pay|repay|payments?|"
    r"instal{1,2}ments?|emis?|due|make up|catch up|double|twice|two|both|when|how long|"
    r"how much|by what|how many|weeks?|months?|deadline|days?|time to|"
    r"kab|kitn[iae]|dugna|duguna|dono|do kis\w*|kis[ht]\w*|agli|agle|paisa|paise|byaj|byaaj|shulk)\b|"
    r"कब|कितन|दुगन|दोगुन|दोनों|अगल|फीस|शुल्क|चार्ज|ब्याज|अतिरिक्त|किश्त|किस्त|भरन|पैसे|\d",
    re.IGNORECASE,
)
# A missed word or a request to repeat the existing fee is not a missed payment.
_MISHEARD = re.compile(r"\bmiss(?:ed)? (?:what|that|the (?:last |first )?(?:word|part|number|answer|bit))\b", re.IGNORECASE)
_PAYOUT_GAP = re.compile(r"\b(?:deposit|payout|amount received|cash in hand) (?:is )?short(?:fall)?\b", re.IGNORECASE)


def payout_gap(text: str) -> bool:
    return bool(_PAYOUT_GAP.search(text))


def unpriced_question(text: str) -> bool:
    """The supported statements supply neither late charges nor a catch-up schedule."""
    text = " ".join(text.split())
    if _COST.search(text):
        return True
    text = _PAYOUT_GAP.sub("", _MISHEARD.sub("", text))
    return bool(_DELAY.search(text) and _TERM.search(text))
