"""Decide, in code, whether what she said matches her loan.

Two steps, both deterministic:
1. assign(): find the numbers and the schedule in her words and decide which fact each one is about, using
   the words around it ("haath mein", "kat", "har hafte", "kul"). If Samjho just asked about one fact and she
   answers with a bare number, it is about that fact.
2. judge(): compare each assigned value with the loan's true value using the tolerances in app/loan.py.

An LLM may later suggest assignments (app/extract.py), but it never decides green or red.
"""

import re
from dataclasses import dataclass
from itertools import pairwise
from typing import cast

from app.hi_numbers import (
    ParsedNumber,
    allow_frequency_fallback,
    leading_multiplier,
    parse_digit_run,
    parse_duration,
    parse_frequency,
    parse_numbers,
)
from app.loan import FACTS, TOLERANCE, Loan, truth

CUES = {
    # "ke baad" / "baaki" ("after that" / "the rest"): "50,000 mein se 1590 kam karne ke baad 48,410" (29 Nov call)
    "cash_in_hand": r"haath|hath|haat|hand|mil(?:e|eg|eng|ta|te|ega|enge|egi)|aay?(?:e|eg|enge|ega|egi)|aaeg|cash|nakad|disburs|ke baad|baaki|bachenge|हाथ|मिल|आए|आये|आएंगे|आयेंगे|नकद|के बाद|बाकी|बचेंगे",
    "deductions": r"\bkat|kaat|cut|fees?\b|bi+ma\b|bee?ma|insurance|charge|processing|deduct|kam kar|kam ho|कट|काट|फीस|बीमा|चार्ज|कम कर|कम हो",
    "instalment": r"kisht|kist|qist|emi\b|instal+ment|bhar(?:na|ni|ne|ungi|enge)|jama|\bden?[ae]\b|har haft|har mahin|har week|weekly|monthly|every (?:week|month)|हर हफ्ते|हर हफ़्ते|हर महीने|किस्त|किश्त|भर|जमा|देना|देने",
    "total": r"\bkul\b|total|milakar|mila ke|wapas|waapas|vapas|lauta|return|repay|कुल|वापस|लौटा|मिलाकर",
}
_CUE_RE = {fact: re.compile(pattern, re.IGNORECASE) for fact, pattern in CUES.items()}
_COMBINED_DEDUCTION = re.compile(
    r"total\s+(?:of\s+)?(?:the\s+)?(?:fees?\s+(?:and|plus|\+)\s+insurance|insurance\s+(?:and|plus|\+)\s+fees?)\b",
    re.IGNORECASE,
)
_WEAK_CUE = re.compile(r"ke baad|baaki|के बाद|बाकी", re.IGNORECASE)
# A number directly followed by these is a count of weeks/months/instalments, not rupees.
_COUNT_AFTER = re.compile(
    # A full stop may sit between them: "52. हफ्तों तक" (speech to text, 30 Nov retest) made 52 a second instalment.
    r"^[\s.,।]*(?:hafte|hafton|haftey|week|weeks|mahine|mahino|month|months|kisht|kishte|kishton|installments?|instalments?|"
    r"baar|din|days?|हफ्ते|हफ़्ते|हफ्तों|हफ़्तों|महीने|महीनों|किस्त|किस्तें|किस्तों|बार|दिन|दिनों)",
    re.IGNORECASE,
)
# A number directly followed by these is the amount things are taken out of ("50,000 mein se ..."): the loan
# itself, not her answer for any fact.
# English too: "a loan of fifty thousand and from that there will be deduction of ..." (friend 2, 30 Nov).
_OUT_OF_AFTER = re.compile(
    r"^\s*(?:rupaye|rupay|rupees|rs\.?|रुपये|रुपए)?\s*,?\s*(?:and\s+)?"
    r"(?:mein se|me se|main se|out of|में से|मे से|from (?:that|this|it|which)|of which)",
    re.IGNORECASE,
)
# "a loan of fifty thousand", "loan 50,000 ka": she is naming the loan, not saying what reaches her hand.
_LOAN_BEFORE = re.compile(r"(?:loan|लोन)\s*(?:of|is|amount|ka|का|की)?\s*(?:rs\.?|₹)?\s*$", re.IGNORECASE)
_WINDOW = 32  # characters either side of a number in which a cue word counts
# Clause breaks: a cue word only counts for numbers in the same clause, so in
# "har hafte 1095 dena hai, kul 56,940" the "kul" belongs to 56,940 and not to 1095.
_CLAUSE = re.compile(r"[,;:.!?।]|\b(?:aur|and|phir|then|fir)\b|और|फिर", re.IGNORECASE)
# Her own words for the schedule, quoted back to her ("aapne kaha 'har mahine'"), not our label "monthly".
_FREQ_WORDS = re.compile(
    r"(?:har|agle|ek|do|pandrah|15)\s+(?:hafte|hafta|mah(?:i|ee)n[ae]|din|week|month)\w*|weekly|monthly|"
    r"हर\s+(?:हफ्ते|हफ़्ते|मह[ीि]न[ेा]|माह|दिन)|अगले\s+(?:हफ्ते|हफ़्ते|महीने)|हफ्ते|महीने|\bhafte\b|\bmahine\b|\bweek\b|\bmonth\b",
    re.IGNORECASE,
)
_MAX_DEDUCTION_SHARE = 0.2  # a "deduction" bigger than this share of the loan is not a deduction
_MONDAY = r"(?:som[vw]aa?r|monday|सोमवार|मंडे)"
_DAYS = (
    rf"(?:{_MONDAY}|mangalvar|mangalvaar|budhvar|budhvaar|guruvar|guruvaar|shukravar|shukravaar|shanivar|"
    r"shanivaar|ravivar|ravivaar|tuesday|wednesday|thursday|friday|saturday|sunday|"
    r"मंगलवार|बुधवार|गुरुवार|शुक्रवार|शनिवार|रविवार)"
)
_NEXT = r"(?:agle|agla|agli|aglee|next|अगले|अगला|अगली)"
_PAYMENT = r"(?:किस्त|किश्त|kisht|kist|payment|instal{1,2}ment)"
_NEXT_DAY = re.compile(rf"{_NEXT}\s+(?:{_PAYMENT}\s+)?{_DAYS}", re.IGNORECASE)
# The recheck supplies a Monday anchor. A different weekday, denial, question or
# second possible date cannot establish a seven-day interval.
_MONDAY_REPLY = re.compile(
    rf"(?:(?:जी|हाँ|हां|ji|haan|yes),?\s+)?"
    rf"(?:on |(?:the )?{_NEXT} {_PAYMENT} (?:(?:is )?due )?(?:on )?)?"
    rf"{_NEXT} (?:{_PAYMENT} )?{_MONDAY}(?: को| ko)?"
    rf"(?:(?: {_PAYMENT})? (?:(?:भर|दे)न[ाी] (?:है|होग[ाी])|दूँगी|दूंगी|भरूँगी|भरूंगी|होगी|"
    r"hai|(?:de|bhar)n[ai] (?:hai|hog[ai])))?[.!।]*",
    re.IGNORECASE,
)
_NEXT_WEEK = re.compile(
    r"(?:saat|7|सात)\s+(?:din|दिन|days)|"
    r"(?:ek|1|एक)\s+(?:hafte|हफ्ते|हफ़्ते|week)\s+(?:baad|बाद|later)",
    re.IGNORECASE,
)
_NEXT_MONTH = re.compile(
    r"(?:agle|agla|next|अगले|अगला)\s+(?:mahine|month|महीने)|(?:tees|30|तीस)\s+(?:din|दिन|days)", re.IGNORECASE
)


@dataclass(frozen=True)
class Evidence:
    fact: str
    value: float | str  # float for amounts, str for frequency
    quote: str
    confident: bool = True
    alternatives: tuple = ()
    guessed: bool = False  # assigned by size alone, with no cue word nearby
    parts: int = 1  # deductions said as fee plus insurance
    conflict: bool = False  # two different amounts for this fact and no correction between them


@dataclass(frozen=True)
class Verdict:
    fact: str
    status: str  # "green" | "amber" | "red" | "grey"
    said: object = None
    quote: str = ""
    reason: str = ""


def _freq_quote(text: str, freq: str) -> str:
    """The words she used for the schedule the parser settled on ("mahine nahi, har hafte" quotes "har hafte")."""
    marks = {"weekly": ("haft", "week", "हफ"), "monthly": ("mahin", "maheen", "month", "महीन", "महिन", "माह")}.get(freq, ())
    for m in _FREQ_WORDS.finditer(text):
        if any(k in m.group(0).lower() for k in marks):
            return m.group(0)
    return freq


def _clause_bounds(text: str, n: ParsedNumber) -> tuple[int, int]:
    lo, hi = 0, len(text)
    for m in _CLAUSE.finditer(text):
        if m.end() <= n.start:
            lo = m.end()
        elif m.start() >= n.end:
            hi = m.start()
            break
    return lo, hi


def _nearest_cue(text: str, n: ParsedNumber) -> str | None:
    best, best_dist = None, _WINDOW + 1
    c_lo, c_hi = _clause_bounds(text, n)
    lo, hi = max(c_lo, n.start - _WINDOW), min(c_hi, n.end + _WINDOW)
    for fact, rx in _CUE_RE.items():
        for m in rx.finditer(text, lo, hi):
            dist = n.start - m.end() if m.end() <= n.start else max(0, m.start() - n.end)
            if _WEAK_CUE.fullmatch(m.group(0)):
                # "...आएंगे ना और उसके बाद 1000 ₹95 हर हफ्ते" (take 2, 30 Nov): "after that" before the number lost
                # to nothing, so her instalment counted as cash in hand. A connective yields to a real cue word.
                dist += 4
            if dist < best_dist:
                best, best_dist = fact, dist
                if fact == "total" and _COMBINED_DEDUCTION.match(text, m.start(), c_hi):
                    best = "deductions"
    return best


def _is_count(text: str, n: ParsedNumber) -> bool:
    return n.value <= 120 and bool(_COUNT_AFTER.match(text[n.end :]))


def _closest_by_size(loan: Loan, value: float) -> str | None:
    best, best_gap = None, 0.45
    for fact in ("cash_in_hand", "deductions", "instalment", "total"):
        t = truth(loan, fact)
        gap = abs(value - t) / t
        if gap < best_gap:
            best, best_gap = fact, gap
    return best


def _gap(loan: Loan, fact: str, value: float) -> float:
    t = truth(loan, fact)
    return abs(value - t) / t


# Between "1000" and "95" in "1000. 95": speech to text sometimes cuts one spoken amount ("ek hazaar
# pachaanve") at a pause. Only a full stop or space may sit between the parts; a comma is a list.
_SPLIT_GAP = re.compile(r"^[\s.।]+$")
# Inside a three-piece amount ("1. 1000 ₹95") a rupee sign may also sit between the parts (filmed call, 30 Nov).
# Not for two pieces: "1000. ₹590" is usually the fee and the insurance said as a list.
_SPLIT_GAP_3 = re.compile(r"^[\s.।₹]+$")


def _join_split_amounts(text: str, numbers: list[ParsedNumber]) -> list[ParsedNumber]:
    """Rejoin "1000. 95" into 1095: a round thousand (or hundred) then a smaller number after a pause."""
    out: list[ParsedNumber] = []
    for n in numbers:
        # "56. 1000. 940": speech to text wrote "chhappan hazaar nau sau chaalees" as three pieces, the middle one the
        # thousand itself (filmed volunteer call, 30 Nov); likewise "1. 1000 ₹95" for 1,095.
        if len(out) >= 2:
            a, mid = out[-2], out[-1]
            if (mid.value == 1000 and mid.raw.strip() == "1000" and 0 < a.value < 1000 and a.value == int(a.value)
                    and 0 < n.value < 1000 and n.value == int(n.value)
                    and _SPLIT_GAP_3.match(text[a.end : mid.start] or "x") and _SPLIT_GAP_3.match(text[mid.end : n.start] or "x")):
                out[-2:] = [ParsedNumber(a.value * 1000 + n.value, text[a.start : n.end], a.start, n.end,
                                         a.confident and mid.confident and n.confident, ())]
                continue
        prev = out[-1] if out else None
        # "1000 ₹95 हर हफ्ते" (take 2): a rupee sign before a two-digit tail of a round thousand is one amount.
        # A longer tail ("1000. ₹590") is usually the fee and the insurance said as a list, so it stays apart.
        if (prev is not None and prev.value >= 1000 and prev.value % 1000 == 0 and 0 < n.value < 100
                and n.value == int(n.value) and "₹" in text[prev.end : n.start]
                and _SPLIT_GAP_3.match(text[prev.end : n.start])):
            out[-1] = ParsedNumber(
                prev.value + n.value, text[prev.start : n.end], prev.start, n.end, prev.confident and n.confident, ()
            )
            continue
        if prev is not None and _SPLIT_GAP.match(text[prev.end : n.start] or "x"):
            # "48. thousand four hundred and ten" (English self-test call, 30 Nov): the pause cut "48" off its
            # "thousand", which then read as 1,410 and was added to the fee as a second deduction.
            mult = leading_multiplier(n.raw)
            if mult and 0 < prev.value < mult and prev.value == int(prev.value) and mult <= n.value < 2 * mult:
                out[-1] = ParsedNumber(
                    prev.value * mult + (n.value - mult),
                    text[prev.start : n.end],
                    prev.start,
                    n.end,
                    prev.confident and n.confident,
                    (),
                )
                continue
            unit = 1000 if prev.value >= 1000 and prev.value % 1000 == 0 else 100 if prev.value % 100 == 0 else 0
            if unit and 0 < n.value < unit and n.value == int(n.value):
                out[-1] = ParsedNumber(
                    prev.value + n.value, text[prev.start : n.end], prev.start, n.end, prev.confident and n.confident, ()
                )
                continue
        out.append(n)
    return out


# She corrects herself: "हाथ में 48,410... नहीं, पूरे 50,000 आएंगे", "48 hazaar... nahi nahi 48,410", "weekly, wait no,
# monthly". The first value used to win, so a self-correction to the wrong answer was graded green (simulator, 30 Nov).
_CORRECTION = re.compile(
    r"(?:नहीं|नही|nahi|no)[\s,.।!]+(?:नहीं|नही|nahi|no)(?![\u0900-\u0963\u0966-\u097F])|\bno\s*,?\s*wait\b|\bwait\s*,?\s*no\b|\bsorry\b|"
    r"\bi mean\b|\bactually\b|मतलब|\bmatlab\b|गलत|\bgalat\b|(?:नहीं|नही)(?![\u0900-\u0963\u0966-\u097F])\s*,|\b(?:nahi|no)\s*,",
    re.IGNORECASE,
)
# A number she says is not it: "48,410 nahi, pura 50,000". Not "1095 nahi bhar paungi" (a worry about paying).
_NEGATED_AFTER = re.compile(
    r"^\s*(?:rupaye|rupay|rupees|rs\.?|रुपये|रुपए)?\s*(?:nahi|nahin|not|नहीं|नही)(?![\u0900-\u0963\u0966-\u097F])"
    r"(?!\s+(?:bhar|भर|de\b|दे|chuka|चुका|pa\b|पा|milenge\s+kya|मिलेंगे\s+क्या))",
    re.IGNORECASE,
)
# Only remove the denied number. A later correction can still supply an answer.
_NEGATED_BEFORE = re.compile(
    r"(?:\b(?:not|never)|\b(?:is|was|will|wo|do|does|did|would|should|can)n['’]?t|\bcannot)"
    r"\s+(?:(?:be|receive|get|take|pay|repay|deduct|cut|think|it['’]s|it is|exactly|around|even)\s+){0,3}"
    r"(?:(?:rs\.?|rupees|₹)\s*)?$",
    re.IGNORECASE,
)
# Repeating what Samjho said before saying what she thinks: "aapne bola 48,410 milenge, lekin mere hisaab se pura 50,000".
_ECHO_BEFORE = re.compile(r"(?:aapne|आपने|aap ne)\s+(?:bola|kaha|बोला|कहा)|you said|you told me|aap bol rahe|आप बोल रहे", re.IGNORECASE)
# An amount can be the basis of a calculation, a component, or someone else's
# figure. Do not infer what she herself owes from any of these. Match next to
# the number so a new amount following a correction remains usable.
_OTHER = r"(?:she|he|(?:my |the )?(?:sister|brother|neighbou?r|friend|other borrower))"
_OTHER_ACTION = r"(?:(?:will|would|should|is to|has to)\s+)?(?:gets?|receive[sd]?|pays?|repays?|paid|got)"
_RECIPIENT = r"(?:didi|behen|bhai|usko|unko|दीदी|बहन|भाई|उसको|उनको)(?:\s+(?:ko|को))?"
_COST = r"(?:interest|insurance|fees?|bya+j|bi+ma|beema|ब्याज|ब्याज़|बीमा|फीस)"
_FRACTION = r"(?:half|quarter|double|twice|\d+\s*/\s*\d+)"
_BASIS_BEFORE = re.compile(
    rf"(?:\b{_OTHER}\s+{_OTHER_ACTION}|"
    rf"{_RECIPIENT}|\b{_FRACTION}(?:\s+of)?|"
    rf"(?:before|excluding|without)\s+{_COST}(?:\s+is)?)\s+(?:(?:rs\.?|rupees|₹)\s*)?$",
    re.IGNORECASE,
)
_BASIS_AFTER = re.compile(
    rf"^\s*(?:(?:rupees|rupaye|रुपये|रुपए)\s+)?(?:"
    rf"(?:(?:is\s+)?what\s+)?{_OTHER}\s+{_OTHER_ACTION}\b|"
    r"(?:is\s+)?(?:her|his|their)\s+(?:payout|loan|instal{1,2}ment|payment|amount|total)\b|"
    rf"{_RECIPIENT}\s+(?:mil|मिल|bhar|भर|den|दे)|"
    r"divided\s+by\b|(?:ka|ki|kaa|का|की)\s*(?:aa?dh[ai]|आध[ाी]|chauthai|चौथाई))",
    re.IGNORECASE,
)
_ADDITIONAL_COST = re.compile(
    # The separate component may be in the next sentence. Only accept a short
    # bridge of label words, never jump over another amount or a correction.
    r"^\s*(?:(?:rupees|rupaye|रुपये|रुपए|is|was|the|in|for|का|तो)\s+){0,4}"
    rf"(?:(?:base|{_COST})(?:\s+(?:hai|है))?)?[\s,.।]*(?:(?:and|then|और)\s+)?"
    rf"(?:(?:before|excluding|excludes|without|plus|\+|extra|के ऊपर|ke upar)\s+(?:(?:the|extra)\s+)?{_COST}|"
    rf"{_COST}\s+(?:(?:is|will be|भी)\s+)?(?:extra\b|separate\b|on top\b|alag\b|अलग))",
    re.IGNORECASE,
)


def _only_a_basis(text: str, number: ParsedNumber, following: ParsedNumber | None) -> bool:
    before = text[max(0, number.start - 80):number.start]
    after = text[number.end:number.end + 80]
    if _BASIS_BEFORE.search(before) or _BASIS_AFTER.match(after):
        return True
    extra = _ADDITIONAL_COST.match(after)
    if not extra:
        return False
    if following and re.search(r"(?:\bplus|\+)\s+(?:the )?(?:insurance|fees?)$", extra[0], re.IGNORECASE):
        # "1000 fee plus insurance of 590" supplies both components. Leave
        # them for normal cue assignment and addition, including wrong sums.
        link = text[number.end + extra.end():following.start]
        if re.fullmatch(r"\s*(?:of|is)?\s*(?:rs\.?|₹)?\s*", link, re.IGNORECASE):
            return False
    return True


# Two different amounts for one fact with no correction ("56940... ya shayad 59640, yaad nahi") are not an answer.
_WEEKDAY = re.compile(
    r"\b(?:every|each)\s+(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b|"
    r"har\s+(?:somvar|mangalvar|budhvar|guruvar|shukravar|shanivar|ravivar)|"
    r"हर\s+(?:सोमवार|मंगलवार|बुधवार|गुरुवार|शुक्रवार|शनिवार|रविवार)|/\s*week\b|\bper\s+week\b|\ba\s+week\b|"
    r"har\s+saat\s+din|हर\s+सात\s+दिन|every\s+(?:seven|7)\s+days|(?:सात|7)\s+दिन\s+में",
    re.IGNORECASE,
)
_HEDGE = re.compile(r"\bya\b|या|\bor\b|shayad|शायद|maybe|ya phir|या फिर", re.IGNORECASE)
_PER_MONTH = re.compile(r"/\s*month\b|\bper\s+month\b|\ba\s+month\b", re.IGNORECASE)


# Colloquial English pairs: "ten ninety-five" is 1,095 and "fifteen ninety" is 1,590 (simulator, 30 Nov); the parser
# read them as 10 and 105. Only two tens-sized words in a row, never before "hundred" or "thousand".
_EN_TEENS_TENS = {w: i for i, w in enumerate(
    ["ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"],
    start=10,
)}
_EN_TEENS_TENS.update({w: 10 * i for i, w in enumerate(
    ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"], start=2,
)})
_EN_ONES = {w: i for i, w in enumerate(["one", "two", "three", "four", "five", "six", "seven", "eight", "nine"], start=1)}
_TT = "|".join(_EN_TEENS_TENS)
_ONES_ALT = "|".join(_EN_ONES)
_EN_PAIR = re.compile(
    rf"\b({_TT})(?:[\s-]({_ONES_ALT}))?\s+({_TT})(?:[\s-]({_ONES_ALT}))?\b(?!\s+(?:hundred|thousand|lakh|crore))",
    re.IGNORECASE,
)


# "forty eight four ten" (48,410), "fifty six nine forty" (56,940): thousands, then a hundreds digit, then the rest.
_EN_THOUSANDS_RUN = re.compile(
    rf"\b({_TT})(?:[\s-]({_ONES_ALT}))?\s+({_ONES_ALT})\s+({_TT})(?:[\s-]({_ONES_ALT}))?\b(?!\s+(?:hundred|thousand|lakh|crore))",
    re.IGNORECASE,
)
# "fifty-six thousand nine forty": the hundreds said as "nine forty" after "thousand" (parsed as 56,009 before).
_EN_AFTER_THOUSAND = re.compile(
    rf"\b(thousand|hazaar|hazar|हज़ार|हजार)\s+({_ONES_ALT})\s+({_TT})(?:[\s-]({_ONES_ALT}))?\b", re.IGNORECASE
)


def _pairs_to_digits(text: str) -> str:
    def run(m: re.Match) -> str:
        head = _EN_TEENS_TENS[m.group(1).lower()] + (_EN_ONES[m.group(2).lower()] if m.group(2) else 0)
        tail = _EN_TEENS_TENS[m.group(4).lower()] + (_EN_ONES[m.group(5).lower()] if m.group(5) else 0)
        if m.group(2) and head < 20 or m.group(5) and tail < 20:
            return m.group(0)
        return str(head * 1000 + _EN_ONES[m.group(3).lower()] * 100 + tail)

    def after_thousand(m: re.Match) -> str:
        tail = _EN_TEENS_TENS[m.group(3).lower()] + (_EN_ONES[m.group(4).lower()] if m.group(4) else 0)
        if m.group(4) and tail < 20:
            return m.group(0)
        return f"{m.group(1)} {_EN_ONES[m.group(2).lower()] * 100 + tail}"

    text = _EN_AFTER_THOUSAND.sub(after_thousand, _EN_THOUSANDS_RUN.sub(run, text))
    return _pairs_only(text)


def _pairs_only(text: str) -> str:
    def value(tens: str, ones: str | None) -> int | None:
        v = _EN_TEENS_TENS[tens.lower()]
        if ones:
            if v < 20:
                return None  # "ten five" is not a number
            v += _EN_ONES[ones.lower()]
        return v

    def sub(m: re.Match) -> str:
        a, b = value(m.group(1), m.group(2)), value(m.group(3), m.group(4))
        return str(a * 100 + b) if a and b else m.group(0)

    return _EN_PAIR.sub(sub, text)


# "kuch nahi katega, poora milega": the classic misconception said in words, with no number in it.
_NOTHING_CUT = re.compile(
    r"kuch\s+nahi\s+kat|कुछ\s+नहीं\s+कट|nothing\s+(?:is\s+|will\s+be\s+)?(?:cut|deducted)|no\s+deductions?|"
    r"koi\s+katauti\s+nahi|कोई\s+कटौती\s+नहीं",
    re.IGNORECASE,
)
_FULL_IN_HAND = re.compile(
    r"poora\s+(?:paisa\s+)?mil|pura\s+(?:paisa\s+)?mil|poore\s+paise\s+mil|पूरा\s+(?:पैसा\s+)?मिल|पूरे\s+(?:पैसे\s+)?मिल|"
    r"get\s+the\s+(?:full|whole)\s+(?:amount|loan)",
    re.IGNORECASE,
)


def _grades_apart(loan: Loan, fact: str, a: float, b: float) -> bool:
    """Two amounts conflict only when both could be her answer and they would not grade the same:
    "56940 ya 57 hazaar kuch" is one answer; "56940 ya shayad 59640" is a guess."""
    if fact == "deductions" or a == b or _gap(loan, fact, b) >= 0.45:
        return False
    return _status(loan, fact, float(a), 1)[0] != _status(loan, fact, float(b), 1)[0]


def _bare_scale(raw: str) -> bool:
    """'हज़ार' or 'thousand' said alone, with no number in front of it."""
    return len(raw.split()) == 1 and leading_multiplier(raw) is not None


def _term_conflict(text: str, loan: Loan) -> bool:
    """Check an explicit duration alongside the weekly answer. Months and years are approximate."""
    if not re.search(r"\b(?:for|tak)\b|तक", text, re.IGNORECASE):
        return False
    duration = parse_duration(text)
    if not duration:
        return False
    count, unit = duration
    if unit == "week":
        return count != loan.instalments
    if unit in ("month", "year"):
        weeks = count * (52 / 12 if unit == "month" else 52)
        return abs(weeks - loan.instalments) > 4
    return False


def assign(text: str, loan: Loan, target: str | None = None, *, monday_recheck: bool = True) -> dict[str, Evidence]:
    """Map her words to facts. `target` is the fact Samjho just asked about, if any."""
    found: dict[str, Evidence] = {}
    if target in TOLERANCE:
        # Only isolated replies to an amount question qualify. Keep the exact input for the read-back.
        digits = parse_digit_run(text)
        if digits is not None:
            return {target: Evidence(target, digits, text)}
        split = re.fullmatch(r"\s*(\d{2})[.।]\s+(\d{3})[.।]?\s*", text)
        if split and target in ("cash_in_hand", "total"):
            return {target: Evidence(target, int(split[1] + split[2]), text)}
    text = _pairs_to_digits(text)
    numbers = _join_split_amounts(text, [n for n in parse_numbers(text) if not _is_count(text, n)])
    if target == "cash_in_hand" and len(numbers) == 2:
        base, cut = numbers
        if (base.value == loan.sanctioned and 0 < cut.value < base.value
                and not text[:base.start].strip() and text[base.end:cut.start].strip().lower() in ("se", "से")
                and text[cut.end:].strip(" .।").lower() in ("kam", "कम")):
            return {target: Evidence(target, base.value - cut.value, text)}
    numbers = [n for n in numbers if not _OUT_OF_AFTER.match(text[n.end :])]
    numbers = [n for n in numbers if not (n.value == loan.sanctioned and _LOAN_BEFORE.search(text[: n.start]))]
    numbers = [n for n in numbers if not _NEGATED_AFTER.match(text[n.end :])]
    numbers = [n for n in numbers if not _NEGATED_BEFORE.search(text[max(0, n.start - 64) : n.start])]
    numbers = [n for n in numbers if not _ECHO_BEFORE.search(text[max(0, n.start - 40) : n.start])]
    numbers = [n for i, n in enumerate(numbers)
               if not _only_a_basis(text, n, numbers[i + 1] if i + 1 < len(numbers) else None)]
    ends: dict[str, int] = {}
    conflicts: set[str] = set()

    deduction_parts: list[ParsedNumber] = []
    answer_target = target if target != "frequency" and len(numbers) == 1 else None
    for n in numbers:
        cue = _nearest_cue(text, n)
        guessed = False
        if cue is None:
            if answer_target:
                cue = answer_target
            else:
                cue, guessed = _closest_by_size(loan, n.value), True
        elif (answer_target == "total" and cue == "instalment"
              and re.fullmatch(r"\s*(?:kisht|kist|किस्त|किश्त)[\s.।]*", text[n.end:], re.IGNORECASE)
              and not text[:n.start].strip() and _gap(loan, "total", n.value) < _gap(loan, cue, n.value)):
            # Preserve the known shorthand "56,000 kisht" for all payments together.
            # An explicit different role like "I repay 48410" otherwise takes priority over proximity.
            cue = answer_target
        if cue is None:
            continue
        if cue == "deductions":
            if n.value <= loan.sanctioned * _MAX_DEDUCTION_SHARE:
                deduction_parts.append(n)
            continue
        # Keep the first thing she said about a fact, unless that was only a guess by size and this one has
        # her own cue word: in "50,000 mein se 1590 kam, baaki 48410 haath mein" the 50,000 is the loan, and
        # 48,410 "haath mein" is her answer (second real call, 28 Nov).
        # A scale word on its own is weak too: in "बाकी हज़ार में। 48,410 रुपये आएंगे" (Hindi retest, 30 Nov) the
        # bare "हज़ार" took the cash-in-hand slot and her 48,410 right after it was ignored.
        if cue in found:
            old = found[cue]
            old_amount = cast(float, old.value)  # Frequency evidence is added after the amount loop.
            weaker = (old.guessed and not guessed) or (_bare_scale(old.quote) and not _bare_scale(n.raw))
            # "एक हज़ार... एक हज़ार पंचानवे": she started the number again and finished it
            restarted = n.raw.startswith(old.quote) and n.value > old_amount
            corrected = restarted or bool(_CORRECTION.search(text, ends[cue], n.start))
            if corrected:
                conflicts.discard(cue)  # the later value is her answer
            elif not weaker:
                # Only two plausible answers conflict ("56940 ya shayad 59640"); a stray "1000" after "uske baad"
                # (after that) is noise and is ignored, as before.
                if not guessed and not old.guessed and _grades_apart(loan, cue, old_amount, n.value):
                    conflicts.add(cue)
                continue
        found[cue] = Evidence(cue, n.value, n.raw, n.confident, n.alternatives, guessed)
        ends[cue] = n.end

    # Two unlabeled amounts do not establish which one is cash and which is repayment.
    if not target and len(found) > 1 and all(ev.guessed for ev in found.values()) and not deduction_parts:
        found.clear()
    if target in TOLERANCE and len(numbers) == 2:
        a, b = numbers
        between = text[a.end:b.start]
        unlabelled_pair = (not between.strip(" ,") and _nearest_cue(text, a) is None
                           and _nearest_cue(text, b) is None and _grades_apart(loan, target, a.value, b.value))
        if a.value != b.value and not _CORRECTION.search(between) and (_HEDGE.search(between) or unlabelled_pair):
            return {target: Evidence(target, a.value, text, conflict=True)}

    # "56940... ya shayad 59640": two close amounts with "or maybe" between them are a guess, even with no cue word.
    for a, b in pairwise(numbers):
        if a.value != b.value and _HEDGE.search(text, a.end, b.start) and not _CORRECTION.search(text, a.end, b.start):
            fact = _closest_by_size(loan, a.value)
            if fact and fact in found and _closest_by_size(loan, b.value) == fact and _grades_apart(loan, fact, a.value, b.value):
                conflicts.add(fact)
    for cue in conflicts:
        old = found[cue]
        found[cue] = Evidence(cue, old.value, old.quote, old.confident, old.alternatives, old.guessed, old.parts, True)

    if deduction_parts:
        total = sum(p.value for p in deduction_parts)
        quote = " + ".join(p.raw for p in deduction_parts)
        confident = all(p.confident for p in deduction_parts)
        found["deductions"] = Evidence("deductions", total, quote, confident, (), False, len(deduction_parts))

    if "deductions" not in found and (m := _NOTHING_CUT.search(text)):
        found["deductions"] = Evidence("deductions", 0.0, m.group(0))
    if "cash_in_hand" not in found and (m := _FULL_IN_HAND.search(text)):
        found["cash_in_hand"] = Evidence("cash_in_hand", float(loan.sanctioned), m.group(0))

    strong_only = bool(target and target != "frequency")
    freq = parse_frequency(text, strong_only=strong_only)
    last = None
    for last in _CORRECTION.finditer(text):
        pass
    if last is not None:
        # "हर हफ्ते... नहीं नहीं, हर महीने": what she says after correcting herself is her answer
        freq = parse_frequency(text[last.end() :], strong_only=strong_only) or freq
    if target == "frequency" and _NEXT_DAY.search(text):
        reply = " ".join(text.split())
        freq = "weekly" if monday_recheck and _MONDAY_REPLY.fullmatch(reply) else None
    elif freq is None:
        if _WEEKDAY.search(text):
            freq = "weekly"  # "every Monday", "1095/week"
        elif _PER_MONTH.search(text):
            freq = "monthly"
        elif target == "frequency":
            # Only a whole day count can answer the recheck. "17 days" is not "7 days".
            if any(m.start() == 0 or not text[m.start() - 1].isalnum() for m in _NEXT_WEEK.finditer(text)):
                freq = "weekly"
            elif _NEXT_MONTH.search(text):
                freq = "monthly"
        if freq and not allow_frequency_fallback(text):
            freq = None
    if freq == "weekly" and _term_conflict(text, loan):
        found["frequency"] = Evidence("frequency", "weekly with a different duration", text)
    elif freq:
        found["frequency"] = Evidence("frequency", freq, _freq_quote(text, freq))
    return found


def _status(loan: Loan, fact: str, value: float, parts: int) -> tuple[str, str]:
    t = truth(loan, fact)
    gap = abs(value - t) / t
    green, amber = TOLERANCE[fact]
    if gap <= green:
        return "green", ""
    if fact == "deductions" and parts == 1 and value in (float(loan.processing_fee), float(loan.insurance)):
        return "amber", "named only one deduction"
    if gap <= amber:
        return "amber", "close but not exact"
    return "red", "does not match the loan"


def judge(loan: Loan, fact: str, ev: Evidence | None) -> Verdict:
    if ev is None:
        return Verdict(fact, "grey", reason="not said")
    if fact == "frequency":
        ok = ev.value == loan.frequency
        return Verdict(fact, "green" if ok else "red", ev.value, ev.quote, "" if ok else f"said {ev.value}")

    if ev.conflict:
        return Verdict(fact, "amber", ev.value, ev.quote, "said two different amounts")
    status, reason = _status(loan, fact, float(ev.value), ev.parts)
    # A word that phone audio often mishears ("pachaas" or "pachpan") only matters if the other reading would
    # change the verdict. Then we ask her to say it again instead of guessing (fail closed).
    if not ev.confident and any(_status(loan, fact, float(a), ev.parts)[0] != status for a in ev.alternatives):
        return Verdict(fact, "amber", ev.value, ev.quote, "unclear word, confirm")
    return Verdict(fact, status, ev.value, ev.quote, reason)


def grade(text: str, loan: Loan, target: str | None = None, *, monday_recheck: bool = True) -> dict[str, Verdict]:
    """Grade spoken facts and the requested target. Set monday_recheck=False for the first frequency probe."""
    evidence = assign(text, loan, target, monday_recheck=monday_recheck)
    verdicts = {fact: judge(loan, fact, ev) for fact, ev in evidence.items() if fact in FACTS}
    if target and target not in verdicts:
        verdicts[target] = judge(loan, target, None)
    return verdicts
