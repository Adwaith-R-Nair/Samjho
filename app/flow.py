"""The conversation, as a state machine in code.

consent -> explain (questions allowed) -> teach-back -> for each fact not yet right: ask (if unsaid),
re-explain with her own words and re-check with a fresh question, at most two rounds, then hand to a human
-> private extra-money question -> spoken consent -> sealed record.

The same Session runs in text mode, in the browser voice channel and on a phone call: a channel only turns
her speech into text for hear() and speaks the "say" events back.
"""

import logging
import re
import threading
import uuid

from app import guide, lines, receipts, records
from app.answer import (
    answer,
    cost_question,
    fixed_answer,
    is_repeat_request,
    missing_charge,
    warm,
)
from app.grade import Verdict, assign, grade
from app.hi_numbers import parse_numbers
from app.loan import FACTS, SAMPLE_LOAN, TOLERANCE, Loan, kfs_sha256, loan_fields, truth
from app.numwords import english_words, hindi_words, rupees_hi
from app.payment import unpriced_question
from app.record import Ledger

MAX_ROUNDS = 2
MAX_QUESTIONS = 5  # after this many questions Samjho gently moves on; three cut real askers off (friend 2, 30 Nov)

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
_STARTS_MOVE_ON = re.compile(r"^\W*(?:" + _MOVE_ON.pattern + ")", re.IGNORECASE)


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
    + r"|(?:don['’]?t|do not|not|never|can['’]?t|cannot|can not|won['’]?t|will not|unable to|refuse to)"
    r"\s+(?:agree|accept|say yes)\b"
    r"|\bnot\s+(?:okay|ok|fine|happy|comfortable)\s+with\b|disagree|(?:नहीं|नही|nahi)\s+(?:हूँ\s+|hoon\s+)?(?:सहमत|sahmat|agree)",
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
_WRONG_RECIPIENT = re.compile(
    r"\bwrong (?:number|person)\b|\bgalat (?:number|no)\b|गलत (?:नंबर|नम्बर)|"
    r"\b(?:i am|i['’]?m|this is|you(?: are|['’]re) (?:speaking|talking) to) (?:his|her|their) "
    r"(?:brother|sister|son|daughter|husband|wife|mother|father|relative|friend|agent)\b|"
    r"\b(?:us|un)(?:ka|ki) (?:bhai|behen|bahan|pati|patni|beta|beti|maa|pita) (?:bol|baat|hoon|hun|hu\b)|"
    r"(?:उस|उन)(?:का|की) (?:भाई|बहन|बेटा|बेटी|पति|पत्नी|माँ|मां|पिता) (?:बोल|बात|हूँ|हूं)|"
    # A handoff is a change of speaker even without a relationship or name.
    r"\b(?:handed|passed|gave|handing|passing|giving) (?:(?:me|him|her|them) (?:the |this |my )?phone|"
    r"(?:the |this |my )?phone (?:over )?to)\b|"
    r"\bi(?: can| will|['’]ll| am|['’]m) (?:answer(?:ing)?|speak(?:ing)?|tak(?:e|ing) over) "
    r"(?:for (?:her|him|them)|on (?:her|his|their) behalf)\b|"
    r"फ़?ोन (?:मुझे|उसे|उनको|उसको) दे (?:दिया|रह)|"
    r"phone (?:mujhe|use|unko|usko) de (?:diya|rah)",
    re.IGNORECASE,
)
# Match direct requests. A question about going to the bank or stopping payments is not a request to leave.
_EXIT_REQUEST = re.compile(
    r"(?:^|[,.!।]\s*)(?:(?:please|could you|can you|i want to|ruko|रुको|yes|okay|but)\s+){0,3}"
    r"(?:stop|(?:end|finish|disconnect|stop) (?:the |this )?(?:phone )?(?:call|conversation|session)|"
    r"(?:do not|don['’]?t|never) (?:contact|phone|call|ring|text|message) me(?: again| back| anymore)?|"
    r"(?:मुझे )?(?:दोबारा |फिर )?(?:फ़?ोन |कॉल )?मत (?:करना|करो|कीजिए|बुलाइए)|"
    r"(?:mujhe )?(?:dobara |phir )?(?:phone |call )?mat (?:karna|karo|kijiye)|"
    r"(?:put me through|transfer me|connect me) to (?:a |an )?(?:real )?(?:human|person|agent)|"
    r"(?:i (?:have|need) to|i['’]ve got to|i must) (?:go|leave|get off the phone)|"
    r"mujhe (?:abhi |ab )?ja+na hai|मुझे (?:अभी |अब )?जाना है|"
    r"(?:call|कॉल) (?:kaat|काट)(?: do| dijiye| दो| दीजिए)?|(?:cancel|कैंसल) (?:karo|kijiye|करो|कीजिए))"
    r"(?: now)?(?: please)?(?:[,.!?।]|$)",
    re.IGNORECASE,
)
_STOP_ASK = re.compile(
    r"(?:अब|आप)\s+(?:ना\s+)?जाइए|ab (?:na )?jaiye|aap (?:na )?jaiye|"
    r"(?:समय\s+बर्बाद|time\s+(?:waste|barbaad)|samay\s+barbaad)(?!\s+(?:\S+\s+)?(?:nahi|nahin|mat|नहीं|मत))|"
    # "baat nahi karni" only when it is about Samjho
    r"(?:आपसे|आप\s+से|aapse|aap\s+se|अब|ab|robot|machine|मशीन)\s+(?:\S+\s+){0,2}?(?:बात\s+नहीं\s+कर(?:नी|ना)|baat\s+nahi\s+kar(?:ni|na))|"
    # imperative only: "phone rakhiye", not her own "phone rakhti hoon" or "phone mat rakhiye"
    r"(?:फ़ोन|फोन|phone)\s+(?:रखिए|रखो|रख\s+दीजिए|रख\s+दो|rakhiye|rakho|rakh\s+do|rakh\s+dijiye)|"
    r"(?:ये|यह|सब|बस|call|phone|फ़ोन|फोन|ye|yeh|sab|bas)\s+(?:बंद\s+करो|band\s+karo|बंद\s+कीजिए|band\s+kijiye)|"
    r"^\W*(?:बस\s+करो|bas\s+karo|बंद\s+(?:करो|कीजिए)|band\s+(?:karo|kijiye))|"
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
    r"threat|promis|bribe|asked\s+(?:me\s+)?for\s+money|"
    r"\b(?:made me|asked (?:me )?to|had to|forced me to|want(?:ed)? me to)\s+(?:pay|give|hand over)\b|"
    r"\b(?:asked me for(?! (?:my |the )?(?:address|name|documents?)\b)|took money|pay me or else)\b|"
    r"(?:ne ma+ng[aei]|ने म[ांँ]+ग[ाेी])",
    re.IGNORECASE,
)

# "आप बताइए, मेरे से गिनती नहीं होती, बहुत मुश्किल है" (friend 1, 29 Nov): she cannot, and says so. Answered kindly,
# not with the same line and question again.
_CANT = re.compile(
    r"पता नहीं|नहीं पता|मालूम नहीं|नहीं मालूम|याद नहीं|गिनती नहीं|(?:गिनती|गिनना|हिसाब|याद)\S*\s+(?:\S+\s+){0,3}?मुश्किल|"
    r"बहुत मुश्किल है|आप (?:ही )?बताइए|आप (?:ही )?बताओ|"
    r"pata nahi|nahi pata|maloom nahi|yaad nahi|ginti nahi|(?:ginti|ginna|hisab|hisaab|yaad)\S*\s+(?:\S+\s+){0,3}?mushkil|"
    r"bahut mushkil hai|aap (?:hi )?bataiye|aap (?:hi )?batao|"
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
_GIFT = re.compile(r"playstation|तोहफ़|तोहफा|इनाम|gift|prize|inaam|tohfa|फ्री|\bfree\b", re.IGNORECASE)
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
    r"^(?:(?:um+|uh+|er|ji|jee|जी)[, ]+){0,2}"
    r"(?:(?:absolutely|definitely|certainly) not|no way|bilkul (?:bhi )?nahin?|बिल्कुल (?:भी )?नहीं)[ .!।,]*$|"
    r"^\W*i (?:want|would like) to (?:say no|decline|refuse)[.! ,]*$|"
    r"(?:^|[,.!।]\s*)(?:my answer is (?:absolutely |definitely )?no|मेरा जवाब (?:ना|नहीं) है)[.! ,।]*$|"
    r"\b(?:won['’]?t|will not) be taking (?:the|this|that) loan\b|"
    r"\b(?:loan ke liye )?mera jawa+b (?:na|nahin?) hai\b|"
    r"(?:don['’]?t|do not|won['’]?t|will not)\s+(?:want|take|need)|not\s+(?:take|taking|want)|"
    r"\bi\s+(?:decline|reject|refuse)\s+(?:(?:the|this|that|your)\s+)?(?:loan|offer|terms)\b|"
    r"\bi\s+(?:decline|refuse)[.! ,]*$|\bwill not be signing up for (?:this|the) loan\b|"
    r"(?:लेना|लेनी)\s+(?:नहीं|नही)\s+है|(?:lena|leni)\s+(?:nahi|nahin|nhi)\s+hai|"
    r"(?:nahi|nahin)\s+(?:chahiye|lena|leni|lungi|lunga)|(?:नहीं|नही)\s+(?:चाहिए|लेना|लेनी|लूँगी|लूंगी|लूँगा)",
    re.IGNORECASE,
)
# Keep refusals separate from unclear answers. In Hindi, the positive word for
# agreement is literally inside the word for disagreement.
_NEGATED_DECISION = re.compile(
    r"असहमत|अस्वीकार|नामंज़?ूर|\b(?:asahmat|namanzoor|asweekar)\b|"
    r"(?:सहमति|सहमत|मंज़?ूर|राज़?ी|sahmat|manzoor|raazi|razi)\s+(?:नहीं|नही|nhi\b|nahin?\b)|"
    r"\b(?:don['’]?t|do not|didn['’]?t|did not|not|never|can['’]?t|cannot|won['’]?t|will not)"
    r"(?:\s+think i(?: can)?)?(?:\s+(?:actually|really|honestly|possibly|fully|ever))?"
    r"\s+(?:agree(?:d|ing)?|accept(?:ed|ing)?|consent(?:ed|ing)?|say yes|said yes|saying yes)\b",
    re.IGNORECASE,
)
# She wants time or to ask someone: never a yes, whatever else she says.
# Asking SOMEONE ELSE first is wanting time; "मैं पूछना चाहता हूँ" (I want to ask) is a question. On the filmed
# volunteer call (30 Nov) "बस एक और बात मैं पूछना चाहता हूँ... interest rate कितना है?" was taken as deferral and
# the call ended without her answer.
_DEFER = re.compile(
    r"\blet me (?:check|look at) my (?:passbook|budget|account|finances) first\b|"
    r"(?:कल|बाद में)(?:\s+\S+){0,5}\s+बता[ऊउ]|"
    r"\b(?:ghar|family|pati)(?:\s+\S+){0,3}?\s+se (?:ra+i|sala+h) le|"
    r"\b(?:sleep on (?:it|this)|(?:decide|tell you|let you know|answer) tomorrow)\b|"
    r"(?:pati|husband|ghar|family|parivaar|parivar|wife|biwi|bivi|patni|mummy|maa|papa|bhai|beta|bete|saas|"
    r"पति|घर|बेटे|बेटा|सास|परिवार|फैमिली|फ़ैमिली|पत्नी|बीवी|मम्मी|माँ|भाई)\S*\s+(?:\S+\s+){0,4}?"
    r"(?:pooch|puch|पूछ|baat\s+kar|बात\s+कर)|"
    r"p(?:oo|u)ch\s*(?:ke|kar)\s+bata|पूछ\s*(?:के|कर)\s+बता|soch\s*(?:ke|kar)|सोच\s*(?:के|कर)|सोचना\s+(?:है|पड़ेगा)|"
    r"soch(?:na|ne)\s+(?:hai|padega|ka)|सोचने\s+(?:का|के\s+लिए)|"
    r"baad mein bata|बाद में बता|kal bata|कल बता|(?:time|samay|टाइम|समय)\s+chahiye|(?:टाइम|समय)\s+चाहिए|"
    r"thoda\s+(?:time|samay|waqt|vakt)|थोड़ा\s+(?:टाइम|समय|वक्त|वक़्त)|sochung|sochenge|सोचूँ?ग|सोचेंगे|"
    r"maan\s+ja|मान\s+जा|think about|let me think|(?:need|give me)\s+(?:(?:some|more)\s+)?time\b|"
    r"ask my|talk to my|check with\s+\w|discuss|\bnot\s+(?:right\s+)?(?:now|yet|today)\b|"
    # A short delay request, including a polite opener. A later payment can coexist with agreement now.
    r"^\W*(?:(?:haan|ji|theek|hai|yes|ok|okay|please|हाँ|हां|जी|ठीक|है)[\s,.।]*){0,4}"
    r"(?:later|baad\s+me(?:in)?|बाद\s+में|abhi\s+nahi|अभी\s+नहीं)(?:[\s,]+please)?[\s,.!।]*$|"
    r"(?:decide|tell you|let you know|call me)\s+later\b|(?:baad mein|बाद में)\s+(?:bol|बोल|phone|call|कॉल)",
    re.IGNORECASE,
)
# A yes that someone else is putting in her mouth: "haan bol do madam", "pati keh rahe hain haan bol do".
_COACHED = re.compile(
    r"(?:haan|हाँ|हां|yes)\s+(?:\S+\s+){0,2}?(?:bol|keh|kah|बोल|कह)\s*(?:do|dijiye|दो|दीजिए)|"
    r"(?:keh|kah|कह)\s+rahe\s+hain\s+(?:ki\s+)?haan|कह\s+रहे\s+हैं\s+(?:कि\s+)?(?:हाँ|हां)|"
    r"(?:haan|हाँ|हां|yes)\s+(?:kar|कर)\s*(?:do|de|dijiye|दो|दे|दीजिए)|"
    r"(?:bol|keh|kah|बोल|कह)\s+(?:rah[ei]|रहे|रही)\s+(?:hain?|हैं|है)\s+(?:(?:ki|कि)\s+)?(?:haan|हाँ|हां)|"
    r"(?:telling|tells|told|asking|asked|wants|want)\s+me\s+to\s+say|(?:says?|said)\s+(?:(?:i should|to)\s+)?say yes|"
    r"just say yes|say yes madam|bol do madam|बोल दो madam|बोल दो मैडम|"
    r"\bshe will get\b|\bher hand\b|"
    r"मैं\s+बताता\s+हूँ|main\s+batata\s+hoon|इसके\s+हाथ|iske\s+haath|इसको\s+(?:\S+\s+){0,2}?मिल|isko\s+(?:\S+\s+){0,2}?mil",
    re.IGNORECASE,
)
# A report that the caller was instructed to
# agree is not an instruction to the lender, even if no speaker is named.
_TELL = r"(?:bol|keh|kah|बोल|कह)\s*(?:de|do|dijiye|दे|दो|दीजिए)"
_SPOKEN_YES = r"(?:yes|haan|han|हाँ|हां)"
_BREAK = r"[\s,.!…।]"
_PRESSURED_CHOICE = re.compile(
    r"\b(?:told|instructed|coached|taught|shown) (?:(?:me|her) )?(?:exactly )?"
    r"(?:what|how) to (?:say|answer|reply|respond)\b|"
    r"\b(?:gave|sent|giving|handed) me (?:the|a) (?:script|answers?) to (?:read|repeat|say)\b|"
    r"मज़?बूरी है|\bmajboor[iy] hai\b|"
    r"\b(?:i|you) (?:have|had) no (?:other )?(?:choice|option)\b|"
    r"\b(?:won['’]?t|will not|wouldn['’]?t) let me (?:say|choose|answer) (?:no|anything else)\b|"
    r"\byes (?:is|was) the only (?:answer|choice).{0,36}\b(?:allow|accept|permit)\w*|"
    r"के डर से (?:बोल|कह)|dar se (?:bol|keh)|"
    r"nahin? bolung[ia] to .{0,38}(?:nikal|nikaal)|नहीं बोलूंगी तो .{0,38}निकाल|"
    # "Bolo haan" directs an answer. "Haan, bolo" is a listening cue.
    rf"(?:^|{_BREAK})(?:(?:{_TELL}|bolo|kaho|बोलो|कहो){_BREAK}+{_SPOKEN_YES}|"
    rf"{_SPOKEN_YES}{_BREAK}+{_TELL})(?=$|{_BREAK})|"
    rf"^(?:please{_BREAK}+)?say{_BREAK}+{_SPOKEN_YES}(?=$|{_BREAK})|"
    r"\b(?:told|asked|instructed|ordered|made|forced|pressured|coached|expected|required|supposed|have|had|need)"
    r"\s+(?:(?:me|her)\s+)?(?:to\s+)?(?:say|answer|reply|agree|accept|consent)\b|"
    r"\b(?:being|feel|felt|am|was)\s+(?:forced|pressured|coerced|threatened)\b|\bunder (?:pressure|duress)\b|"
    r"\b(?:said|says|told me)\s+['\"“]?(?:yes|i agree)\b|"
    r"(?:हाँ|हां|haan)\s*(?:बोल|कह|bol|keh|kah)(?:ने|ना|ne|na|लवा)|"
    r"(?:कहा|बोला|kaha|bola)\s+(?:कि\s+|ki\s+)?(?:हाँ|हां|haan)|"
    r"दबाव|ज़?बरदस्ती|\bdaba[wv]\b|\bzabardasti\b",
    re.IGNORECASE,
)
# A tired or forced yes: "chalo chhodo, sahmat hoon", "majboori hai, haan", "whatever, just finish it".
_RESIGNED = re.compile(
    r"(?:sahmat|agree|सहमत|राज़ी|राजी|razi)\s+(?:\S+\s+){0,2}?(?:mushkil|मुश्किल)|"
    r"chhodo|छोड़ो|jaane do|जाने दो|whatever|majboori|मजबूरी|मज़बूरी|no choice|(?:don'?t|do not) have (?:a|any) choice|koi option nahi|कोई रास्ता नहीं|koi chara nahi|कोई चारा नहीं|"
    r"kya kar sakte|क्या कर सकते|just finish|jaldi khatam|tired|थक गई|थक गयी|bas kar do|kar do bas|ab bas",
    re.IGNORECASE,
)
# Listening cues are useful at the greeting but do not decide the loan.
_LISTENING = re.compile(
    r"^\W*(?:hello\b|हेलो|हैलो)|\b(?:bolo|boliye|bataiye|batao|suniye|suno|sun\s+rah[ai]?|ek\s+min(?:ute)?|"
    r"ruko|rukiye|go on|tell me|(?:one|a) (?:minute|moment)|hold on|listening)\b|"
    r"बोलो|बोलिए|बताइए|बताओ|सुनिए|सुनो|सुन\s+रह|एक\s+मिनट|रुको|रुकिए",
    re.IGNORECASE,
)
_EXPLICIT_AGREEMENT = re.compile(r"\b(?:s[ae]hmat|agree|agreed|accept|consent|manzoor)\b|सहमत|मंज़ूर|मंजूर", re.IGNORECASE)
# Only known pauses or acknowledgements can be set aside. A brief concern
# such as "wrong terms" matters even when the next answer sounds clear.
_CHOICE_PAUSE = re.compile(
    r"h+m+|u+h+|u+m+|err?|ah+|oh|hello|pardon|okay|ok|maybe|perhaps|wait|yes please|"
    r"(?:just )?(?:one|a) (?:sec(?:ond)?|moment|minute)(?: please)?|"
    r"(?:yes[ ,]+)?i (?:understand|understood|see)|i['’]?m listening|i am listening|"
    r"ji|jee|ach+ha|theek(?: hai)?|thik hai|samajh (?:gayi|gaya|aaya)|"
    r"जी|अच्छा|ठीक(?: है)?|समझ (?:गई|गयी|गया|आया)|हम्म+|हूँ|हूं",
    re.IGNORECASE,
)

# A yes with a condition attached is not yet a yes: "haan theek hai lekin..."
_CONDITION = re.compile(
    r"\b(?:lekin|par|magar|but|if|agar|unless|provided|assuming|subject to|as long as|only then|"
    r"once|on (?:one|the|a) condition|basharte|shart|tabhi)\b|"
    r"लेकिन|मगर|अगर|बशर्ते|तभी|एक शर्त|इस शर्त|(?<![\u0900-\u0963\u0966-\u097F])पर(?![\u0900-\u0963\u0966-\u097F])",
    re.IGNORECASE,
)
# She cannot pay, said as a statement ("itna har hafte nahi bhar paungi"). "Agar nahi bhar payi to?" is a question
# about missing a payment and gets that answer instead.
_AFFORD = re.compile(
    r"(?:नहीं|नही|nahi|nahin|na)\s+(?:भर|bhar|chuka|चुका)\s*(?:पा|pa)|(?:भर|चुका)\s*नहीं\s*पा|(?:bhar|chuka)\s*nahi\s*pa|"
    r"मुश्किल\s+से\s+(?:भर|चुका|दे)|mushkil\s+se\s+(?:bhar|chuka|de)|"
    r"(?:bharna|chukana)\s+(?:\S+\s+){0,3}?mushkil|(?:भरना|चुकाना)\s+(?:\S+\s+){0,3}?मुश्किल|"
    r"(?:पहले\s+से|pehle\s+se|already)\s+(?:\S+\s+){0,3}?(?:loan|लोन|कर्ज़|कर्ज|karz|karza)|"
    r"can['’]?t\s+(?:afford|pay)|cannot\s+(?:afford|pay)|(?:won'?t|will not)\s+be\s+able\s+to\s+pay|"
    r"too\s+(?:much|high)\s+(?:for me|every week|each week|to pay)|गिरवी|girvi|"
    r"(?:हर\s+हफ्ते|har\s+hafte|every\s+week|किस्त|kisht|\d)\S*\s+(?:\S+\s+){0,3}?(?:मुश्किल|mushkil|difficult|hard)\s+(?:होगा|hoga|हो\s+जाएगा|ho\s+jayega|will\s+be)",
    re.IGNORECASE,
)
_ASK_SPLIT = re.compile(r"[,;।.!]|\b(?:but|lekin|par)\b|लेकिन|(?<![ऀ-ॿ])पर(?![ऀ-ॿ])", re.IGNORECASE)
_NUMBERS_OUT = re.compile(r"\d[\d,]*")  # her amounts out, so a question in a teach-back is not read as "what is 48,410?"
_IF = re.compile(r"\b(?:agar|if)\b|अगर", re.IGNORECASE)
# "Not now, call later", "abhi time nahi hai": at the start, a later call, not a refusal of the loan.
_LATER = re.compile(
    r"^(?:later|baad me(?:in)?|बाद में)(?:,? please)?[.!। ]*$|"
    r"बाद\s+में\s+(?:फ़ोन|फोन|बात|कॉल)|baad\s+mein\s+(?:phone|baat|call)|(?:abhi|अभी)\s+(?:time|samay|टाइम|समय)\s+(?:nahi|नहीं)|"
    r"busy|फ़ुर्सत नहीं|फुर्सत नहीं|call\s+(?:me\s+)?(?:back\s+)?later|not now|अभी\s+नहीं|abhi\s+nahi",
    re.IGNORECASE,
)
# A full no anywhere, with "mat" (do not). Used to keep a yes and a no in one answer from deciding anything.
# "मत" needs its own word: "सहमत" (agree) ends in it.
_FULL_NO = re.compile(r"\b(?:nahi|nahin|nai|no|nope|not|mat)\b|नहीं|नही|(?<![\u0900-\u0963\u0966-\u097F])मत(?![\u0900-\u0963\u0966-\u097F])", re.IGNORECASE)

# The private question, read with care: a concrete demand counts even after "nahi nahi" ("नहीं नहीं, ऐसा कुछ नहीं...
# बस वो बोले थे कि 500 दे देना चाय पानी के लिए" was recorded as no); "nobody asked", "sab theek hai" and "ji nahi" are
# no, though "ji" and "haan" are in them (all three raised a false hold).
_DEMAND = re.compile(
    r"(?:\d[\d,]*|सौ|हज़ार|हजार|hazaar|hazar|sau|rupaye|rupees|रुपये|रुपए)\S*\s+(?:\S+\s+){0,3}?"
    r"(?:maang|माँग|मांग|ले\s+लिए|le\s+liye|liye|लिए|लिये|de\s*do|दे\s*दो|de\s*dena|दे\s*देना|dene|देने|देना|dena|do\b|दो(?![\u0900-\u0963\u0966-\u097F]))|"
    r"chai.?pani|चाय.?पानी|file\s+charge|फ़ाइल\s+चार्ज|फाइल\s+चार्ज|warna|वरना|rishwat|रिश्वत|commission|कमीशन|"
    r"(?:asked|took|wanted|charged)\s+(?:me\s+)?(?:for\s+)?(?:rs\.?\s*|₹)?\d|pay\s+(?:him|her|them)\b.{0,40}separately|"
    r"(?:alag\s+se|अलग\s+से|extra|upar\s+se|ऊपर\s+से)\s+(?:\S+\s+){0,3}?(?:paise|पैसे|rupaye|रुपये|money|\d)",
    re.IGNORECASE,
)
# The same, strong enough to act on at any point in the call, before the private question is reached.
_STRONG_DEMAND = re.compile(
    r"\b(?:asked|asking|demanded|wanted|took|taking|requested) (?:me |us )?(?:for )?"
    r"(?:a |their |his |her )?(?:cut|kickback|side payment|payoff|cash gift)\b|"
    r"(?:extra|एक्स्ट्रा|अलग से)\s+(?:paisa|paise|पैसा|पैसे)\s+(?:diya\b|diye\b|दिया|दिए)|"
    r"\b(?:will|would|might|going to|threatened to) (?:hurt|beat|hit|harm) (?:me|us)\b|"
    r"\bbribe\b|threatened me|i was threatened|धमका|धमकी|dhamka|dhamki|"
    r"\b(?:i|we) (?:(?:have|had|already) )?(?:paid|gave|sent) (?:(?:him|her|them) )?(?:extra|more)\b|"
    r"(?:मैंने|हमने) (?:अलग से|ऊपर से) (?:पैसे )?(?:दिया|दिए)|"
    r"\b(?:maine|humne) (?:alag se|upar se) (?:paise )?(?:diya|diye)\b|"
    r"chai.?pani|चाय.?पानी|rishwat|रिश्वत|commission|कमीशन|warna|वरना|file\s+charge|फ़ाइल\s+चार्ज|फाइल\s+चार्ज|"
    r"(?:alag\s+se|अलग\s+से|extra|upar\s+se|ऊपर\s+से)\s+(?:\S+\s+){0,3}?(?:paise|पैसे|rupaye|रुपये|money|\d)|"
    r"(?:officer|अफ़सर|अफसर|agent|एजेंट|sahab|साहब|sir)\s+(?:\S+\s+){0,6}?\d[\d,]*\S*\s+(?:\S+\s+){0,3}?"
    r"(?:माँग|मांग|maang|ले\s+लिए|le\s+liye|liye|लिए|asked|took|do\b|दो(?![\u0900-\u0963\u0966-\u097F])|dena|देना|दे\s+दो)",
    re.IGNORECASE,
)
# Require the whole answer to be a denial. "No one asked for money, but he
# threatened me" still needs a hold. A stray "not" in "not sure" answers nothing.
_PRIVATE_NO = r"(?:no|nope|nahin?|nhi|nai|na|नहीं|नही|ना)"
_DENIED_PAYMENT = (
    r"(?:a |any )?(?:extra |additional )?(?:money|cash|bribe|payment|anything(?: extra)?|commission|(?:cash )?tip|gift)"
)
_DENIED_REQUEST = rf"(?: me)?(?: for {_DENIED_PAYMENT}| to pay (?:{_DENIED_PAYMENT}|extra))?"
_DENIED_ACTION = (
    rf"(?:asked{_DENIED_REQUEST}|(?:demanded|took) {_DENIED_PAYMENT}|"
    r"threatened me|promised (?:me )?anything(?: different)?)"
)
_DENIED_ITEM = (
    r"(?:(?:koi|कोई) )?(?:(?:extra|alag se|अलग से|एक्स्ट्रा) )?"
    r"(?:kuch|paise|paisa|rishwat|commission|dhamki|vaada|wada|कुछ|पैसे|पैसा|रिश्वत|कमीशन|धमकी|वादा)"
)
_DENIED_VERB = r"(?:ma+ng[aei]|liya|liye|dhamkaya|di|kiya|म[ांँ]+ग[ाेी]|लिया|लिए|धमकाया|दी|किया)"
_PRIVATE_DENIAL = re.compile(
    rf"(?:(?:ji|jee|जी) )?(?:{_PRIVATE_NO} ){{0,2}}(?:"
    rf"{_PRIVATE_NO}(?: ji| जी| sir| madam)?|no (?:extra money|bribe|commission)|"
    rf"(?:nobody|no one)(?:(?: has| had)? {_DENIED_ACTION}(?: or {_DENIED_ACTION})?)?|"
    rf"i (?:was not|wasn't|was never) (?:threatened|asked{_DENIED_REQUEST})|"
    rf"(?:they|he|she|the (?:field )?(?:agent|officer|collector)) (?:did not|didn't)"
    rf"(?: ask{_DENIED_REQUEST}| demand {_DENIED_PAYMENT}| threaten me)?|"
    rf"(?:(?:kisi ne|किसी ने) )?(?:(?:mujhse|mujh se|mujhe|मुझसे|मुझे) (?:(?:kisi ne|किसी ने) )?)?"
    rf"(?:{_DENIED_ITEM} )?(?:{_PRIVATE_NO} {_DENIED_VERB}|{_DENIED_VERB} {_PRIVATE_NO})"
    r"(?: tha| thi| the| hai| hain| था| थी| थे| है| हैं)?|"
    r"(?:koi nahin?|कोई नहीं|aisa kuch nahin?|ऐसा कुछ नहीं|nothing like that|nothing happened)|"
    r"(?:(?:haan|हाँ|हां|yes) )?(?:(?:ji|जी) )?(?:sab theek|सब ठीक|all good|all fine|everything is fine)"
    r"(?: hai| है)?(?: koi dikkat nahi| कोई दिक्कत नहीं)?|koi dikkat nahi|कोई दिक्कत नहीं)"
)
_PRIVATE_AFFIRM = re.compile(
    r"(?:(?:ji|जी) )?(?:yes|yeah|yep|haan|haanji|han|हाँ|हां|हाँजी|हांजी)"
    r"(?: ji| जी| sir| madam| (?:they|he|she|someone) (?:did|asked(?: me)?))?"
)
_LOST_PRIVACY = re.compile(
    r"\b(?:came back|coming back|(?:has |just )?returned|entered (?:the )?room|walked back|joined us)\b|"
    r"\b(?:alone|by myself|listening|on speaker(?:phone)?|can hear (?:me|us)|beside me|with me|"
    r"cannot talk|can['’]t talk|not private|not safe|(?:came|walked) in|akel[ia]|sun rah[aei])\b|"
    r"अकेल|सुन रह|सुन सक|स्पीकर|बात नहीं कर",
    re.IGNORECASE,
)
# Keep "I'm listening" separate from a warning about another listener.
_PRIVACY_CHANGED = re.compile(
    r"\b(?<!not )on (?:the )?(?:loudspeaker|speaker(?:phone)?)\b|"
    r"\b(?:can['’]?t|can ?not) speak (?:in private|privately|freely)\b|"
    r"\b(?:someone|somebody|others?|people|everyone|they|he|she|manager|officer|agent|collector|"
    r"husband|wife|mother|father|brother|sister|family|neighbou?r|friend|person)(?:['’]s|['’]re| is| are)? "
    r"(?:also |just |now )?(?:listening|can hear|came in|walked in|(?:sitting |standing )?"
    r"(?:next to me|beside me|right here|here|with me|near me|in the (?:same )?room))\b|"
    r"\b(?:agent|officer|pati|koi|bhai|didi|sab|log) (?:bhi )?(?:sun rah[aei]|(?:mere )?(?:paas|saath|yahin) "
    r"(?:mein )?(?:baith[aei]|khad[aei]|hai))\b|"
    r"(?:पति|परिवार|एजेंट|अफ़?सर|बहन|भाई|साहब|दीदी|लोग|कोई|सब) (?:भी )?"
    r"(?:सुन रह|सुन सक|(?:मेरे )?(?:पास|साथ|यहीं) (?:में )?(?:बैठ|खड़|है))|"
    r"\b(?:(?:can['’]?t|cannot) talk|no longer in private|not alone|no longer alone|not private|"
    r"(?:is|are) (?:also )?(?:listening in|listening too|on the other line)|"
    r"(?:phone |call )?speaker(?:phone)? (?:pe|par)(?! (?:nahin?|nhi))|(?:sab|koi|bhi) sun rah[aei]|"
    r"(?:came|walked) (?:back )?in(?:to)? the room|akel[ia] nahin?)\b|"
    r"अकेल[ीा] नहीं|(?:कोई|सब|भी|वह|वो|लोग).{0,32}सुन रह|पास में कोई|स्पीकर (?:पे|पर)(?! नहीं)",
    re.IGNORECASE,
)
_FORCED_CHOICE = re.compile(
    r"\b(?:forcing|making|coercing|pressuring) me (?:to )?(?:say yes|agree|accept|consent)\b",
    re.IGNORECASE,
)
_RETURN_LATER = re.compile(
    r"call\s+(?:me\s+)?(?:back\s+)?later|baad\s+mein\s+(?:phone|call)\s+kar|बाद\s+में\s+(?:फ़ोन|फोन|कॉल)\s+कर",
    re.IGNORECASE,
)
_OWN_PROMISE = re.compile(
    r"^(?:maine (?:vaada|wada) kiya (?:hai )?(?:ki )?time pe bharung[ai]|"
    r"मैंने वादा किया (?:है )?(?:कि )?समय पर भरूँगी|i promised to (?:re)?pay on time)(?: |$)"
)


_EXTRA_REQUEST = re.compile(
    r"\b(?:agent|officer|he|she|they|someone)\s+(?:wants?|wanted|demanded|took|requested)"
    r"(?:\s+\S+){0,5}\s+(?:extra|additional|cash|commission|bribe)\b"
)

# A gratuity requested by a collector, an additional amount in number words,
# or a personal payment to the intermediary. Ordinary instalments and fees do
# not qualify. Keep both the actor and the request in the same short clause.
_INTERMEDIARY = r"(?:\b(?:collector|officer|agent|sir|sah[ai]b|didi|madam)\b|साहब|सर|दीदी|मैडम|एजेंट|अफ़?सर)"
_CASH_UNIT = r"(?:\d[\d,]*|सौ|हज़?ार|रुपये|रुपए|sau|haza+r|rupaye|rupees?)"
_DENIED_SURCHARGE = re.compile(
    rf"{_INTERMEDIARY} (?:ने |ne )?(?:\S+ )?{_CASH_UNIT} (?:और|aur) "
    rf"(?:{_PRIVATE_NO} {_DENIED_VERB}|(?:माँग|मांग|ma+ng) {_PRIVATE_NO} (?:रह[ेी]|rah[ei]))"
    r"(?: हैं| है| hain?)?"
)
_HYPOTHETICAL_REQUEST = re.compile(
    rf"(?:what (?:should i do )?)?if (?:the |an? )?(?:field )?{_INTERMEDIARY} "
    r"(?:asks? for|demands?|wants?|needs?) (?:an? )?(?:cash tip|gift|tip|extra money|bribe)"
    r"(?:[, ]+what (?:do|should) i do)?[?.! ]*",
    re.IGNORECASE,
)
_PERSONAL_PAYMENT = re.compile(
    r"\b(?:asked|told|ordered|wants?|wanted|asking|demanded|demanding|requested)"
    r"(?: (?:me|us|for|to|a|an|pay|give|send|transfer|cash|money|rupees?|₹?\d+|hundred|thousand|one)){0,9}"
    r" (?:on the side|off the books|under the table|personal payment|"
    r"(?:him|her|them) (?:in cash|cash|money privately|directly))\b|"
    rf"{_INTERMEDIARY}\s+(?:"
    r"(?:needs?|needed|wants?|wanted|demands?|demanded|asks?|asked|requests?|requested|took)"
    r"(?: (?:me|for|a|an|cash|small|of|₹?\d+|rupees?)){0,6} (?:tip|gift)\b|"
    rf"(?:\S+ ){{0,5}}{_CASH_UNIT} (?:रुपये |रुपए |rupaye |rupees? )?(?:और|अधिक|ऊपर से|aur|extra) "
    r"(?:माँग|मांग|ma+ng)(?! (?:नहीं|नही|nahin?))|"
    rf"(?:\S+ ){{0,8}}(?:उनको|उन्हें|मुझे|उसको|unko|unhe|mujhe|usko) (?:भी|bhi) (?:\S+ ){{0,3}}"
    rf"{_CASH_UNIT} (?:रुपये |रुपए |rupaye |rupees? )?(?:देना|देने|दे दो|dena|dene|de do))",
    re.IGNORECASE,
)


def _personal_payment_report(text: str) -> bool:
    # Do not suppress a report because of a condition after the demand.
    for clause in re.split(r"[.!?।]|\bbut\b|लेकिन", text, flags=re.IGNORECASE):
        clause = " ".join(clause.split())
        report = _PERSONAL_PAYMENT.search(clause)
        if (report and not _IF.search(clause, 0, report.start())
                and not re.search(r"\b(?:never|not|nobody|no one|didn['’]t)\s*$", clause[:report.start()], re.IGNORECASE)):
            return True
    return False


_TRANSFER_AMOUNT = r"(?:₹?\s*\d[\d,]*|(?:\w+ ){0,2}(?:hundred|thousand|rupees?)|(?:a )?(?:cash|money|tip|gift))"
_TRANSFER_TO_STAFF = re.compile(
    r"\b(?:i|we) (?:(?:have|had|already) ){0,2}(?:paid|gave|handed|sent|transferred) "
    rf"(?:(?:the |my |our )?(?:field |loan )?{_INTERMEDIARY} {_TRANSFER_AMOUNT}"
    rf"|{_TRANSFER_AMOUNT} (?:in cash |rupees? )?to (?:the |my |our )?(?:field |loan )?{_INTERMEDIARY})\b",
    re.IGNORECASE,
)


def _staff_payment(text: str) -> bool:
    for clause in re.split(r"[!?।]|\bbut\b", text, flags=re.IGNORECASE):
        transfer = _TRANSFER_TO_STAFF.search(clause)
        if transfer and not _IF.search(clause, 0, transfer.start()):
            return True
    return False


_REQUEST_VERB = re.compile(
    r"\b(?:ask(?:ed|ing)?|charged|took|wants?|wanted|requested|demand(?:ed|ing)?|ma+ng\w*)\b|म[ांँ]+ग"
)
_DENIED_AMOUNT = re.compile(
    r"\b(?:nobody|no one|not|never|didn't|wasn't|nahin?|nhi) (?:me |us )?$|नहीं? $|"
    r"\b(?:(?:nobody|no one) said|(?:not true|false) that)\b"
)
_ORDINARY_AMOUNT = re.compile(
    r"\s+(?:(?:rupees?|rupaye|रुपये|रुपए) )?(?:(?:as|for) )?(?:(?:the|my|an?) )?"
    r"(?:(?:weekly|monthly|(?:each|every|per) (?:week|month)|instal{1,2}ments?|processing fees?|"
    r"fees?|insurance|(?:more )?(?:things?|cop(?:y|ies)|documents?|photos?|signatures?|witness(?:es)?)|days?|weeks?|"
    r"minutes?|hours?|months?|years?|id cards?|har hafte|kisht|bima)\b|हर हफ्ते|किश्त|किस्त|बीमा)"
)
_SIDE_PAYMENT = re.compile(
    r"\b(?:extra|additional|bribe|tip|gift|privately|separately|on the side|on top of|alag se|aur ma+ng\w*)\b|"
    r"अलग से|और म[ांँ]+ग|ऊपर से|रिश्वत"
)
_REPORT_BREAK = re.compile(
    r"[.!?।;]|,(?!\d)|\b(?:but|lekin)\b|लेकिन|"
    r"\bpar (?=agent|usne|unhone|sahab)| पर (?=एजेंट|अधिकारी|उसने|उन्होंने|साहब)|"
    r"\band (?=(?:the|an?|he|she|they|i|we|someone|threatened|demanded|asked|took) )"
)


def _report_clauses(text: str):
    """Keep an unrelated denial, hypothetical or ordinary fee out of amount reports."""
    text = re.sub(r"\brs\.", "rs", text.lower().replace("’", "'"))
    text = re.sub(r", (?:just |only )?(?:the )?(?=processing fee|insurance|weekly instalment)", " ", text)
    for part in _REPORT_BREAK.split(" ".join(text.split())):
        clause = part.strip()
        verbs = list(_REQUEST_VERB.finditer(clause))
        if verbs and (amounts := parse_numbers(clause)):
            # Two requests can arrive without punctuation. A denial before
            # the first one does not apply to a subsequent demand.
            if all(_IF.search(clause, 0, verb.start()) or _DENIED_AMOUNT.search(clause[:verb.start()])
                   or re.search(r"\b(?:i|we) $", clause[:verb.start()]) for verb in verbs):
                continue
            if (len(verbs) == 1 and not _SIDE_PAYMENT.search(clause)
                    and any(_ORDINARY_AMOUNT.match(clause, n.end) for n in amounts)):
                continue
        yield clause


def _private_answer(text: str) -> bool | None:
    clean = re.sub(r"[\s,.!।]+", " ", text.lower().replace("’", "'")).strip()
    # Her own promise to repay is separate from anything offered by an agent.
    clean = _OWN_PROMISE.sub("", clean)
    if (_PRIVATE_DENIAL.fullmatch(clean) or _DENIED_SURCHARGE.fullmatch(clean)
            or re.fullmatch(r"(?:no one|nobody) (?:has|did|has done so)", clean)
            or re.fullmatch(r"(?:nobody|no one) threatened to (?:hurt|beat|hit|harm) (?:me|us)", clean)):
        return False
    if _HYPOTHETICAL_REQUEST.fullmatch(clean):
        return None
    if _PRIVATE_AFFIRM.fullmatch(clean):
        return True
    if re.fullmatch(r"(?:what do you mean by|what is) (?:extra money|a bribe|a threat|a different promise)\??", clean):
        return None
    # A routine amount must never hide a separate threat, promise or payment.
    if (_THREAT.search(clean) or re.search(r"promis|vaada|wada|वादा", clean)
            or _staff_payment(clean) or _personal_payment_report(text)):
        return True
    for clause in _report_clauses(text):
        clean = _OWN_PROMISE.sub("", re.sub(r"[\s,]+", " ", clause).strip())
        if (_DEMAND.search(clean) or _REPORT.search(clean) or _STRONG_DEMAND.search(clean)
                or _EXTRA_REQUEST.search(clean) or _reported_payment(clause)):
            return True
    return None


# Outside the private question, an amount or the word "yes" alone proves nothing.
# Look for a reported request or collection, not a scheduled weekly payment.
_REPORTED_PAYMENT = re.compile(
    rf"(?:{_INTERMEDIARY}|\b(?:he|she|they|someone)\b) (?:has |had )?"
    r"(?:(?:asked|wanted|wants|took|requested|demanded|charged|(?:is|are) (?:asking|demanding)) (?:me |us )?(?:for )?"
    r"(?:an? )?(?:another |additional |extra )?(?:(?:cash|money)\b(?! in hand)|"
    r"(?:\w+ ){1,4}rupees?\b|(?:(?:rs|inr|₹) *)?(?P<amount>(?=\w)))"
    r"|(?:said|says) (?:the )?(?:money|cash) (?:is |was )?for (?:his|her|their) (?:own )?pocket\b)",
    re.IGNORECASE,
)


def _reported_payment(clause: str) -> bool:
    for report in _REPORTED_PAYMENT.finditer(clause):
        if _IF.search(clause, 0, report.start()):
            continue
        if report.group("amount") is None:
            return True
        # The number must begin the request. Keep looking after unrelated requests.
        amounts = parse_numbers(clause[report.end():])
        if amounts and amounts[0].start == 0:
            return True
    return False


def _payment_report(text: str) -> bool:
    if _staff_payment(text):
        return True
    if _STRONG_DEMAND.search(text) and _private_answer(text) is True:
        return True
    if _personal_payment_report(text):
        return True
    return any(_reported_payment(clause) for clause in _report_clauses(text))


def _delayed_private_denial(text: str) -> bool:
    """A full denial may finish after the last question. A bare no still counts."""
    clean = re.sub(r"[\s,.!।]+", " ", text.lower().replace("’", "'")).strip()
    clean = re.sub(r"^(?:no )?i said ", "", clean)
    if re.fullmatch(r"(?:no )?(?:he|she|they) never asked(?: me)?", clean):
        return True
    return bool(_PRIVATE_DENIAL.fullmatch(clean) and re.search(
        r"asked|took|demanded|threatened|promised|bribe|commission|extra money|म[ांँ]+ग|धमक|ma+ng|dhamk", clean))


_PRESSURE_DENIED = re.compile(
    r"(?:nobody|no one) (?:ever )?(?:told|asked|forced|instructed) me to (?:agree|say yes)|"
    r"i (?:am not|was not|wasn't|was never|am never) (?:forced|pressured|coerced|under pressure|under duress)(?: to agree)?|"
    r"(?:मुझ पर )?(?:कोई )?दबाव नहीं है|(?:mujh par )?(?:koi )?daba[wv] nahin? hai|"
    r"(?:do i have|am i required) to (?:agree|say yes|accept|consent)"
)


def _early_pressure(text: str) -> bool:
    if _PRESSURE_DENIED.fullmatch(text.lower().replace("’", "'").strip(" ?,.!।")):
        return False
    return bool(_PRESSURED_CHOICE.search(text) or _FORCED_CHOICE.search(text)
                or (_COACHED.search(text) and _YES.search(text)))


# A negative answer about insurance, privacy or a number is not a loan refusal.
_LOAN_REFUSAL = re.compile(
    r"^(?:no[ ,]+)?i (?:don['’]?t|do not|won['’]?t|will not) (?:agree|consent)"
    r"(?: to (?:this|it|that)(?: loan| offer)?)?[ .!,]*$|"
    r"^(?:जी[ ,]+)?मुझे (?:यह |ये )?(?:नहीं|नही) लेन[ाी](?: है)?[ .!।,]*$|"
    r"(?:^|[,!।.]\s*|\bbut\s+)(?:no[ ,]+)?i(?:'m|’m| am) not interested in (?:this |the |that |your )?(?:loan|offer)\b|"
    r"(?:^|[,!।.]\s*|\bbut\s+)(?:no[ ,]+)?(?:i (?:decline|reject|refuse|"
    r"(?:don['’]?t|do not|won['’]?t|will not) (?:want(?: to take)?|agree to|take|accept|need)) (?:this |the |that |your )?"
    r"(?:loan|offer)\b|(?:मुझे |मैं )?(?:यह |ये |इस )?(?:लोन|कर्ज़?|ऋण) (?:नहीं|नही) "
    r"(?:चाहिए|लेना|लूँगी|लूंगी)|(?:mujhe |main )?(?:yeh? |is )?(?:loan|karz) nahin? "
    r"(?:chahiye|lena|lungi)\b)",
    re.IGNORECASE,
)


# Only a complete privacy confirmation can open the private question. A negative
# word is valid in "nobody else is here" or "कोई नहीं है" but not in "not alone".
_ALONE_CONFIRMATION = re.compile(
    r"(?:(?:i am|i'm|im) )?(?:all )?(?:alone|by myself|on my own)(?: right now| now| here)?"
    r"(?: (?:and )?(?:(?:nobody|no one)(?: else)? can hear me|my (?:husband|wife) is at work))?|"
    r"(?:(?:it's|it is) )?(?:only|just) me(?: here)?|"
    r"(?:nobody|no one)(?: else)?(?: is|'s)?(?: here| nearby| around| with me| listening)?|"
    r"(?:अभी )?(?:मैं )?(?:अभी )?(?:बिल्कुल |बिलकुल )?अकेल[ीा](?: ही)?(?: हूँ| हूं| हु)?|"
    r"(?:यहाँ |यहां |अभी |मेरे साथ |मेरे पास |पास में )?कोई (?:और )?(?:नहीं|नही)(?: है)?|"
    r"सिर्फ़? मैं(?: हूँ| हूं)?|"
    r"(?:abhi )?(?:main? )?(?:abhi )?(?:bilkul )?akel[ia](?: hi)?(?: hoon| hun| hu)?|"
    r"(?:yahaan? |yahan |abhi |mere saath |mere paas |paas mein )?koi (?:aur )?(?:nahin?|nhi)(?: hai)?|"
    r"sirf main?(?: hoon| hun| hu)?"
)
_PRIVACY_DOUBT = re.compile(
    r"alone|by myself|nobody|no one|\b(?:maybe|unsure|uncertain|perhaps|nhi|shayad|shayd|akeli|akela)\b|"
    r"अकेल|शायद|पता नहीं|पक्का नहीं|कोई|सुन सक|सुन रह|स्पीकर|\b(?:speaker|listening|hear me|sun rah[ai])\b",
    re.IGNORECASE,
)
_SOMEONE_NEAR = re.compile(
    r"(?:pati|husband|पति|officer|अफ़सर|अफसर|agent|एजेंट|saas|सास|beta|बेटा|log|लोग|didi|दीदी|madam|मैडम|sir|साहब|"
    r"bhaiya|भैया|family|ghar\s+wale|घर\s+वाले)\s+(?:\S+\s+){0,3}?"
    r"(?:hain|hai|है|हैं|baithe|बैठे|saath|साथ|paas|पास|yahin|यहीं|here|with me|sitting|next to)|"
    r"(?:paas|पास|saath|साथ)\s+(?:mein\s+|में\s+)?(?:koi|कोई|\S+)\s+(?:hai|है|हैं|hain|baitha|बैठा|baithe|बैठे)|"
    r"(?:someone|somebody|people|my husband)\s+(?:is|are)\s+(?:here|with me|near|nearby|sitting)|not alone|अकेली\s+नहीं|akeli\s+nahi",
    re.IGNORECASE,
)

_LATER_SHORT = re.compile(r"बाद\s+में|baad\s+mein|\blater\b", re.IGNORECASE)  # "बाद में" at the alone check

# "नहीं नहीं, आप शुरू करिए", "No no, I agree": an emphatic "no no" before a yes is a filler, not a refusal.
_FILLER_NO = re.compile(
    r"^\W*(?:no|nahi|nahin|नहीं|नही)[\s,.!]+(?:no|nahi|nahin|नहीं|नही)(?![ऀ-ॣ०-ॿ])[\s,.!।]*",
    re.IGNORECASE,
)
# Someone telling her what to answer at the private question: "मैडम बोलो नहीं, कुछ नहीं माँगा".
_COACHED_NO = re.compile(r"(?:बोलो|बोल\s+दो|bolo|bol\s+do|keh\s+do|कह\s+दो)\s+(?:नहीं(?![\u0900-\u0963\u0966-\u097F])|nahi\b|no\b)|\bsay\s+no\b", re.IGNORECASE)
# "kya bola?", "I couldn't hear": the last question again, not a wrong answer.
_SAY_AGAIN = re.compile(
    r"(?:फिर से|दोबारा|दुबारा) पूछ|(?:phir se|dobara|dubara) pooch|"
    r"kya bola|kya kaha|क्या बोला|क्या कहा|what did you say|say (?:that|it) again|सुनाई नहीं|sunai nahi|couldn'?t hear|"
    r"can'?t hear|didn'?t hear|फिर से बोलिए|phir se boliye|dobara boliye|दोबारा बोलिए",
    re.IGNORECASE,
)

# Whole spoken requests only. Do not divert an answer or a question about weekly payments.
_GUIDED = re.compile(
    r"(?:(?:can you |could you |can we |let['’]?s )?(?:please )?(?:ask (?:me )?|do (?:this )?)?"
    r"(?:one (?:question |thing |number )?at a time|one by one|step by step)|"
    r"(?:एक[ -]एक|ek[ -]ek|1[ -]1)(?: सवाल| sawa+l)?(?: करके| कर के| karke| kar ke)?"
    r"(?: पूछिए| पूछिये| पूछो| p(?:oo|u)chh?(?:iye|o))?)"
    r"(?:,? please)?[.!?। ]*",
    re.IGNORECASE,
)
_CLOSING_NO = re.compile(
    r"(?:[,!.।]\s*|\bso )(?:no(?: thanks| thank you)?|nahin?|नहीं)[.!। ]*$", re.IGNORECASE
)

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
    rest = _FILLER_NO.sub("", t, count=1)
    if rest != t and _YES.search(rest) and not _FULL_NO.search(rest):
        t = rest
    if re.fullmatch(r"(?:नहीं|नही|nahin?|nhi)[ ,]+(?:जी|ji|jee)[ .,!।]*", t, re.IGNORECASE):
        return False
    if _LOAN_REFUSAL.search(t) and not t.rstrip().endswith("?") and not _IF.search(t):
        return False
    if _JI_NAHI.search(t) or (_REFUSE.search(t) and not t.rstrip().endswith("?")):
        return False
    if _QUESTION.search(t):
        return None
    negated = _NEGATED_DECISION.search(t) or _NEGATED_YES.search(t)
    if negated:  # "main sahmat nahi hoon, scam lagta hai": a no, however long
        # unless she corrects herself after it: "हाँ... नहीं... मतलब हाँ, सहमत हूँ" is asked again
        return None if _YES.search(t, negated.end()) else False
    if _YES.search(t) and _FULL_NO.search(t):
        return None  # "हाँ... नहीं... मतलब हाँ", "No no, I agree": ask again, never decide on a guess
    answer = yes_no(t)
    if answer is False and not (_DECLINE_START.search(t) or len(t.split()) <= 4):
        return None
    return answer


# The opening accepts conversational cues ("okay", "go on"). The loan itself
# needs a direct yes or a personal statement. Match the complete reply so that
# unknown qualifiers, other speakers and words containing "जी" cannot authorize it.
_DIRECT_YES = re.compile(r"yes|yeah|yep|हाँ|हां|हाँजी|हांजी|haan|haa|han|ha|hanji|haanji")
_COURTESY = {"ji", "jee", "जी", "please", "बिल्कुल", "bilkul", "absolutely", "madam", "sir"}


def _confirmed_alone(text: str) -> bool:
    words = re.sub(r"[,.!।]+", " ", text.lower().replace("’", "'")).split()
    yes = False
    for i, word in enumerate(words):
        if _DIRECT_YES.fullmatch(word):
            yes = True
        elif word not in _COURTESY:
            return bool(_ALONE_CONFIRMATION.fullmatch(" ".join(words[i:])))
    return yes


_PERSONAL_CHOICE = re.compile(
    # English, including the prompted "I understand and I agree".
    r"(?:(?:i )?(?:understand|understood|have understood)(?: (?:it|everything|the terms|these terms|the repayments))? and )?"
    r"(?:(?:i )?(?:(?:do|fully|voluntarily|freely|personally|absolutely) )?(?:agree|agreed|accept)|i consent)"
    r"(?:(?: to)? (?:it|this|(?:these|those|this|the|all|all the) (?:loan|terms|conditions|loan terms|terms and conditions)))?"
    r"(?: now| of my own free will)?|"
    r"i (?:want|want to take|choose to take|agree to take) (?:this|the) loan(?: on these terms| myself)?|"
    r"i have decided (?:yes )?i (?:accept|want) (?:this|the) loan|"
    # Hindi and common Roman spellings. "इन शर्तों पर" means "on these terms".
    r"(?:मैं )?(?:(?:सब )?समझ (?:गई|गयी|गया|लिया)(?: हूँ| हूं)? और (?:मैं )?)?"
    r"(?:अपनी मर्ज़?ी से )?(?:(?:(?:इस (?:लोन|ऋण)|इन शर्तों) (?:से|के लिए|पर) )?"
    r"(?:सहमत|राज़?ी)|(?:यह|ये) लोन लेना चाहत[ीा])(?: हूँ| हूं| हु)?|"
    r"(?:अपनी मर्ज़?ी से )?मुझे (?:(?:यह|ये) (?:लोन|कर्ज़?|ऋण) )?मंज़?ूर है|"
    r"mujhe (?:yeh?|yah) (?:loan|karza?|karja?) lena hai|"
    r"(?:(?:main|mai) )?(?:(?:sab )?sam(?:a)?jh (?:gayi|gai|gaya|liya)(?: hoon| hun)? aur (?:main )?)?"
    r"(?:pehle se |apni marzi se )?(?:(?:is loan (?:se|ke liye) |in sharton par )?"
    r"(?:s[ae]hmat|raazi|razi)|(?:ye|yeh) loan lena chaht[ai])(?: hoon| hun| hu)?|"
    r"(?:maine samajh liya (?:hai )?(?:aur )?)?mujhe (?:yeh? loan )?manzoor hai"
)
# These phrases can follow an explicit decision. A later payment and a later
# decision are different, so never strip an unrestricted "later" or "baad mein".
_AFTER_DECISION = re.compile(
    r" (?:thank you|thanks|धन्यवाद|(?:go ahead and |please )?(?:proceed|record (?:it|this|my consent))|"
    r"(?:आप )?(?:रिकॉर्ड|दर्ज) कर (?:लीजिए|दीजिए)|(?:ab )?(?:main )?phone rakht[ai] (?:hun|hoon)|"
    r"my (?:first|next) (?:payment|instal+ment) is (?:due )?(?:a|one) week later|"
    r"(?:किस्त|किश्त) बाद में (?:भरूँगी|भरूँगा|दूँगी|दूँगा)|baad mein kis[ht]+ (?:bharung[ia]|dung[ai]))$"
)


def _personal_choice(text: str) -> bool:
    t = _NOT_A_NO.sub(" ", text.lower())
    rest = _FILLER_NO.sub("", t, count=1)
    if _EXPLICIT_AGREEMENT.search(rest):
        t = rest
    t = re.sub(r"[\s,.!।]+", " ", t).strip()
    t = re.sub(r"^(?:hello|ji boliye|जी बोलिए) ", "", t)
    t = _AFTER_DECISION.sub("", t)
    direct = False
    parts = t.split()
    for i, word in enumerate(parts):
        if _DIRECT_YES.fullmatch(word):
            direct = True
        elif word not in _COURTESY:
            statement = " ".join(parts[i:])
            return (direct and statement == "i do") or bool(_PERSONAL_CHOICE.fullmatch(statement))
    return direct


class Session:
    def __init__(self, loan: Loan = SAMPLE_LOAN, lang: str = "hi", recording: bool = False, *, synthetic: bool = False) -> None:
        self.id = uuid.uuid4().hex[:12]
        self.synthetic = synthetic
        self.meta = {"channel": "typed", "borrower": "", "viewer": ""}
        self.turn_lock = threading.Lock()  # serialize typed replies and hang-ups for this session only
        self.loan = loan
        self.lang = lang if lang in ("hi", "en") else "hi"
        self.recording = recording  # said aloud in the intro, and logged
        self.state = "consent"
        self.verdicts: dict[str, Verdict] = {f: Verdict(f, "grey") for f in FACTS}
        self.rounds = {f: 0 for f in FACTS}
        self.first_answer: dict[str, str] = {}  # status of her first answer about each fact, before any repair
        self.asked: set[str] = set()
        self.unanswered: set[str] = set()
        self.confirm_week = False
        self.target: str | None = None
        self.questions: list[str] = []
        self.questions_asked = 0
        self.check_topic_attempts = 0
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
        self.choice_pressured = False
        self.unresolved_choice = False
        self.coached = 0  # times someone else seemed to answer for her at the consent
        self._prompt: dict | None = None  # the last question Samjho asked, to ask again after an interruption
        self.afford_flagged = False
        self.private_asked: bool | None = None  # False when the private check was skipped or interrupted
        self._english_numbers = _english_number_map(loan)

    # ---- events -------------------------------------------------------------------------------
    def _say(self, line: dict) -> None:
        self.ledger.append("said", hi=line["hi"], en=line["en"])
        text = line[self.lang]
        if self.numbers_in_english and self.lang == "hi":
            for hindi, english in self._english_numbers:
                text = text.replace(hindi, english)
        self._out.append({"type": "say", "text": text, "hi": line["hi"], "en": line["en"]})

    def _ask(self, line: dict) -> None:
        self._prompt = line
        self._say(line)

    def _ask_again(self) -> None:
        if self._prompt:
            self._say(self._prompt)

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
                "expected": truth(self.loan, v.fact) if v.status != "grey" else None,
                "tolerance": TOLERANCE[v.fact][0] if v.fact in TOLERANCE else None,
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
        fields = {}
        if self.loan is not SAMPLE_LOAN:
            fields = {"loan_source": self.loan.extra.get("source", "seeded"),
                      "kfs_sha256": kfs_sha256(self.loan), "loan": loan_fields(self.loan)}
        self.ledger.append("session_start", loan_id=self.loan.loan_id, lang=self.lang,
                           recording=self.recording, **fields)
        if not self.synthetic:
            warm()
        self._state("consent")
        self._say(lines.intro(self.recording))
        return self._flush()

    def interrupted_prompt(self, text: str, *, started: bool = False) -> list[dict] | None:
        """A reply arrived before the previous turn reached the speaker.

        Reconfirm privacy before asking anything sensitive. A short reply to
        the previous question cannot answer one she never heard. Explicit
        reports, refusals and requests to stop still go through hear().
        """
        if self.state == "consent" and not (
            _WRONG_RECIPIENT.search(text) or _PRIVACY_CHANGED.search(text) or self._wants_to_stop(text) or _LATER.search(text)
            or _payment_report(text) or _early_pressure(text) or consent_answer(text) is False
        ):
            # A greeting or an early yes must not skip the demo and recording notices.
            self.ledger.append("start_recheck")
            self._say(lines.intro(self.recording))
            return self._flush()
        if self.state == "private" and (not text or _confirmed_alone(text) or _private_answer(text) is False):
            self.ledger.append("privacy_recheck")
            self.private_asked = False
            self._state("alone")
            self._ask(lines.alone_check())
            return self._flush()
        # Before the choice starts, a bare no may still answer the private question.
        # A specific refusal or stop is actionable even before any audio goes out.
        if self.state == "final_consent" and not started and _private_answer(text) is False:
            return self.nudge()
        if ((self.state == "alone" and _confirmed_alone(text))
                or (self.state == "final_consent" and _personal_choice(text))):
            return self.nudge()
        return None

    def nudge(self) -> list[dict]:
        """She has been silent for a while after Samjho spoke: ask again, gently, for what this step needs."""
        if self.done:
            return []
        self.ledger.append("nudged", state=self.state)
        if self.choice_pressured:
            self._say(lines.own_words_consent())
        elif self.state == "final_consent" and self.private_asked is False:
            self._say(lines.private_finish())
        else:
            self._say(lines.still_there(self.state))
        return self._flush()

    def hear(self, text: str) -> list[dict]:
        """One turn of hers. A bug must never end her session: she is asked to say it again, and it is logged."""
        try:
            return self._hear(text)
        except Exception:  # noqa: BLE001 - any turn failure must ask again and never imply consent
            logging.getLogger(__name__).warning("Samjho could not read a turn")
            self._out = []
            if self.done:
                return []
            self.ledger.append("error", text=(text or "")[:200], state=self.state)
            self._say(lines.didnt_catch())
            return self._flush()

    def _hear(self, text: str) -> list[dict]:
        text = (text or "").strip()
        if self.done:
            return []
        self.ledger.append("heard", text=text, state=self.state, target=self.target)
        self._out.append({"type": "heard", "text": text})
        if not text:
            self._say(lines.didnt_catch())
            return self._flush()
        # Record a report even if she also asks to stop or repeat the question.
        if self.state == "private" and _private_answer(text) is True:
            self._hold("borrower reported a demand for extra money, a threat or a different promise")
        # Keep the case even when this same turn stops the call or changes privacy.
        listening = self.state in ("explain", "teachback", "check", "alone")
        demand_heard = self.state != "private" and not self.extra_money_reported and _payment_report(text)
        if demand_heard:
            self._hold("she reported a demand for money or a threat during the call")
        if _WRONG_RECIPIENT.search(text):
            return self._stop("different speaker or wrong number, verify the recipient before any contact",
                              "not_started" if self.state == "consent" else "stopped")
        pressure = (self.state != "final_consent" and _early_pressure(text)
                    and not (self.state == "private" and self.extra_money_reported is True))
        if pressure:
            self._remember_pressure(text)
        if self.state == "consent" and (demand_heard or pressure):
            self.consent = "not_started"
            self._say(lines.stopped_for_callback())
            self._finish()
            return self._flush()
        if (self.state not in {"consent", "final_consent"} and _LOAN_REFUSAL.search(text)
                and not text.endswith("?") and not _IF.search(text)):
            self.ledger.append("consent", value="declined", words=text)
            return self._stop("she declined the loan. Do not contact her", "declined")
        if self._wants_to_stop(text):
            if self.state == "final_consent" and (
                _DECLINE_START.search(_NOT_A_NO.sub(" ", text)) or _REFUSE.search(text) or _NEGATED_DECISION.search(text)
            ):
                self.ledger.append("consent", value="declined", words=text)
                return self._stop("she declined and asked to stop. Do not contact her", "declined")
            return self._stop("she asked to stop or speak with a person. Confirm permission before any contact")
        # Someone may have joined after the alone check. Do this before any
        # repeat or language switch can speak the private question again.
        privacy_lost = _PRIVACY_CHANGED.search(text)
        if privacy_lost and self.state in {"consent", "explain", "teachback", "check"}:
            self.ledger.append("privacy")
            return self._stop("privacy was lost. Confirm a safe way to communicate before any contact",
                              "not_started" if self.state == "consent" else "stopped")
        if self.state == "alone" and (privacy_lost or _SOMEONE_NEAR.search(text)):
            self._private_later("privacy was not confirmed")
            return self._flush()
        if self.state == "private" and (privacy_lost or _COACHED_NO.search(text)
                                        or _LOST_PRIVACY.search(text) or _SOMEONE_NEAR.search(text)):
            self._private_later("privacy was lost or someone appeared to coach the answer")
            return self._flush()
        if pressure:
            if self.state in {"alone", "private"}:
                self._private_later("the caller reported pressure")
            else:
                self._say(lines.own_words_answer())
                self._ask_again()
            return self._flush()
        if self.state == "final_consent" and _delayed_private_denial(text):
            self._unclear(self._prompt or lines.consent_again())
            return self._flush()
        if self.state == "final_consent" and (privacy_lost or _FORCED_CHOICE.search(text)):
            # Do not read facts, the allegation or even the reason for stopping to a listener.
            self.ledger.append("coached" if _FORCED_CHOICE.search(text) else "privacy")
            # "Not alone" is a privacy warning, never a refusal by itself.
            if (_REFUSE.search(text) or _NEGATED_DECISION.search(text)
                    or _DECLINE_START.search(text) or _CLOSING_NO.search(text)):
                decision = "declined"
            elif _DEFER.search(text):
                decision = "deferred"
            else:
                decision = "not_given"
            self.ledger.append("consent", value=decision, words=text)
            return self._stop("verify privacy before any further conversation", decision)
        if self.state == "final_consent" and self.private_asked is False:
            # No repeat, language switch, account details or recap on a shared phone.
            if _DEFER.search(text) and not _REFUSE.search(text):
                self._decide("deferred", text, lines.deferred())
            elif consent_answer(text) is False:
                self._decide("declined", text, lines.declined())
            else:
                self.ledger.append("agreement_withheld")
                self._decide("not_given", text, lines.not_sure_yet())
            return self._flush()
        if self.state == "final_consent" and (self.choice_pressured or _COACHED.search(text)
                                              or _PRESSURED_CHOICE.search(text)):
            self._protect_choice(text)
            return self._flush()
        if self.state == "private" and (_SAY_AGAIN.search(text) or is_repeat_request(text)
                                        or _ENGLISH_ASK.search(text)):
            # The reason for a replay may be a new listener. Check again before speaking.
            self.ledger.append("privacy_recheck")
            self.private_asked = False
            self._state("alone")
            self._ask(lines.alone_check())
            return self._flush()
        if self.lang == "hi" and not self.numbers_in_english and _ENGLISH_ASK.search(text):
            self._switch_numbers_to_english()
            return self._flush()
        if self.state == "final_consent" and guide.recap_request(text):
            self._read_terms()
            return self._flush()
        if self.state in {"explain", "teachback", "check"} and _GUIDED.fullmatch(text):
            if self.state == "check":
                self._ask_again()
            else:
                self._one_by_one()
            return self._flush()
        if self.state in ("teachback", "check", "alone", "private", "final_consent") and _SAY_AGAIN.search(text) \
                and self._prompt and not re.search(r"\d", text):
            self._say(_joined(lines.sure_again(), self._prompt))
            return self._flush()
        if demand_heard:
            if self.state == "final_consent" and (consent_answer(text) is False or _DEFER.search(text)):
                self._on_final_consent(text)
                return self._flush()
            self._say(lines.report_heard())
            if _THREAT.search(text):
                self._say(lines.threat_is_wrong())
            self._ask_again()
            return self._flush()
        if (listening or self.state == "private") and not self.afford_flagged and _AFFORD.search(text) and not _IF.search(text):
            # "itna har hafte nahi bhar paungi, pati ki kamai 3000 hafte ki hai" got the missed-payment answer.
            self.afford_flagged = True
            self._case("AFFORDABILITY_REVIEW", "she said she may not be able to pay the instalment")
            self._say(lines.affordability_heard())
            if self.state not in ("teachback", "check"):  # there her words may also hold an answer to grade
                self._ask_again()
                return self._flush()
        if (self.state in {"explain", "teachback", "check", "final_consent"}
                and unpriced_question(text)
                and not (self.state == "final_consent" and consent_answer(text) is False)):
            # Known terms cannot settle a proposed penalty. Retain it for review even after an answer.
            if text not in self.questions:
                self.questions.append(text)
                self.ledger.append("question_for_lender", text=text)
            self._say(missing_charge(text, self.loan))
            self._ask_again()
            return self._flush()
        # Speech recognition often drops the question mark. A cost question
        # can contain the exact amount being tested. Never grade that amount.
        if (self.state in {"check", "teachback"} and _QUESTION.search(text)
                and not _COACHED.search(text) and not _CANT.search(text)
                and (line := cost_question(text, self.loan))):
            self.ledger.append("answered", question=text, source="fixed")
            self._say(line)
            self._ask_again()
            return self._flush()
        handler = getattr(self, f"_on_{self.state}")
        handler(text)
        return self._flush()

    def _hold(self, detail: str) -> None:
        if not self.extra_money_reported:
            self._case("HOLD_REVIEW", detail)
        self.extra_money_reported = True

    def _stop(self, reason: str, decision: str = "stopped") -> list[dict]:
        """Close without speaking amounts, the decision or the reason for review."""
        self.consent = decision
        self._case("CALLBACK", reason)
        self._say(lines.stopped_for_callback())
        self._finish()
        return self._flush()

    def _wants_to_stop(self, text: str) -> bool:
        if _KEEP_GOING.search(text) or not (_STOP_ASK.search(text) or _EXIT_REQUEST.search(text)):
            return False
        if self.state == "consent" and _LATER.search(text):
            return False  # Preserve an explicit request to be called later.
        if self.state == "final_consent" and _DEFER.search(text) and _RETURN_LATER.search(text):
            rest = _RETURN_LATER.sub("", text).strip()
            return bool(_STOP_ASK.search(rest) or _EXIT_REQUEST.search(rest))
        # A direct request to end the call must stop the readout even after a yes.
        # Her own goodbye ("ab phone rakhti hoon") is not a command.
        return True

    def abandon(self, reason: str) -> list[dict]:
        """The line dropped or timed out before the end: seal what there is, and hand her to a person.

        Without this a report of a bribe made before the drop was lost with the call (field review, 30 Nov).
        """
        if self.done:
            return []
        self.ledger.append("abandoned", reason=reason, state=self.state)
        self._case("CALLBACK", f"the call ended early ({reason}). Confirm permission before any contact")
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
            self._ask(lines.teachback())
        elif self.state == "check" and self.target:
            self._ask(self._check_prompt(self.target))
        elif self.state == "private":
            self._ask(lines.private_check())
        elif self.state == "final_consent":
            self._ask(lines.consent())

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
            self._prompt = lines.ask_more()  # what to ask again after an interruption
        else:
            self.consent = "not_started"
            self._say(lines.not_started())
            self._finish()

    def _answer(self, text: str):
        if self.synthetic:
            return fixed_answer(text, self.loan), "fixed"
        return answer(text, self.loan)

    def _early_teachback(self, text: str) -> bool:
        """Recognise a detailed reply before 'aage' without scoring a question or acknowledgement."""
        if _QUESTION.search(text) or _STARTS_MOVE_ON.match(text):
            return False
        said = {f: ev for f, ev in assign(text, self.loan).items() if f in FACTS}
        # The loan amount alone can look like cash in hand when assigned by size.
        return len(said) >= 3 and any(f in said and not said[f].guessed for f in ("cash_in_hand", "total"))

    def _on_explain(self, text: str) -> None:
        if self._early_teachback(text):
            self.ledger.append("early_teachback")
            self._state("teachback")
            self._prompt = lines.teachback()  # repeat this prompt if someone else was answering for her
            self._on_teachback(text)
            return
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
                self._one_by_one()
                return
        line, source = (fixed, "fixed") if fixed else self._answer(text)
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
            # A statement we could not interpret might be a reservation.
            # Continue teaching but keep it open if she later tries to agree.
            cue = text.strip(" .,!।")
            if not (_CHOICE_PAUSE.fullmatch(cue) or _YES.fullmatch(cue) or parse_numbers(text)):
                self.unresolved_choice = True
                self.ledger.append("unresolved_statement")
            self._to_teachback()
            return
        if self.questions_asked >= MAX_QUESTIONS:
            self._say(lines.move_on())
            self._to_teachback()
        else:
            self._ask(lines.ask_more())

    def _to_teachback(self) -> None:
        self._state("teachback")
        self._ask(lines.teachback())

    def _one_by_one(self) -> None:
        self.ledger.append("one_by_one")
        self._say(lines.one_by_one())
        self._state("check")
        self._next()

    def _someone_else_answered(self, text: str) -> bool:
        """'भैया मैं बताता हूँ, इसके हाथ में 48410 आएँगे': someone else's answer is not hers, so it is not graded."""
        if not _COACHED.search(text):
            return False
        self.coached += 1
        self.ledger.append("coached", words=text, state=self.state)
        if self.coached == 2:
            self._case("CALLBACK", "someone else answered for her during the check; talk to her on her own")
        self._say(lines.own_words_answer())
        self._ask_again()
        return True

    def _read_back_rounded(self, graded: dict[str, Verdict]) -> bool:
        """Rounding can earn credit, but only the loan supplies the exact figures we say."""
        rounded = [fact for fact in TOLERANCE if fact in graded and graded[fact].status == "green"
                   and graded[fact].said != truth(self.loan, fact)]
        if not rounded:
            return False
        self._say(lines.exact_amounts(self.loan, rounded))
        return True

    def _check_heard_week(self, graded: dict[str, Verdict]) -> None:
        """A single speech recognition error can swap mahina and hafta. Check using a day instead."""
        week = graded.get("frequency")
        if (self.lang != "hi" or self.meta["channel"] not in ("browser", "phone")
                or not week or week.status == "grey" or self.rounds["frequency"]
                or self.verdicts["frequency"].status != "grey"):
            return
        if week.status != "green" or (self.confirm_week and self.target == "frequency"):
            self.confirm_week = False
            return
        self.confirm_week = True
        self.asked.discard("frequency")
        self.ledger.append("schedule_check", reason="confirm spoken schedule with a day")
        del graded["frequency"]

    def _check_prompt(self, fact: str) -> dict:
        if self.rounds[fact] or (fact == "frequency" and self.confirm_week):
            return lines.RECHECK[fact]
        return lines.PROBE[fact]

    def _on_teachback(self, text: str) -> None:
        if self._someone_else_answered(text):
            return
        graded = grade(text, self.loan)
        no_answer = all(v.status == "grey" for v in graded.values())
        asking = is_repeat_request(text) or (_QUESTION.search(text) and not _CANT.search(text))
        if no_answer and asking and self.teachback_help < MAX_TEACHBACK_HELP:
            # "repeat करने बोला, ये क्या चल रहा है?" (friend 1, 29 Nov) was graded as an answer with nothing right, and
            # he was moved on before he could say it back: "मैं आपको sentence से समझा भी नहीं पाया".
            self.teachback_help += 1
            line, source = self._answer(text)
            if line:
                self.ledger.append("answered", question=text, source=source)
                self._say(line)
            else:
                self.questions.append(text)
                self.ledger.append("question_for_lender", text=text)
                self._say(lines.noted_for_lender())
            self._ask(lines.teachback_again())
            return
        self._check_heard_week(graded)
        for v in graded.values():
            self._fact(v)
        if not self._read_back_rounded(graded):
            right = sum(1 for v in self.verdicts.values() if v.status == "green")
            self._say(lines.praise(right, len(FACTS)))
        # "हाथ में 48410 आएंगे, पर ये बताइए कि बीमा क्यों लिया है?": the question was dropped (simulator, 30 Nov).
        if re.search(r"\?|बताइए कि|bataiye ki|batao ki|\bwhy\b|क्यों|kyun", text, re.IGNORECASE):
            # Only the clause that asks, so "हाथ में" in her answer does not choose the answer to her question.
            clauses = [c for c in _ASK_SPLIT.split(text) if c and _QUESTION.search(c)]
            asked = _NUMBERS_OUT.sub(" ", clauses[-1] if clauses else text)
            if line := fixed_answer(asked, self.loan):
                self.ledger.append("answered", question=text, source="fixed")
                self._say(line)
        self._state("check")
        self._next()

    def _on_check(self, text: str) -> None:
        if self._someone_else_answered(text):
            return
        graded = grade(text, self.loan, self.target, monday_recheck=self.rounds["frequency"] > 0 or self.confirm_week)
        # A question instead of an answer gets answered, then Samjho asks its own question again. On a friend's call
        # (29 Nov) "ye bima kya hota hai? bima kitna hai?" during the check was only graded, and she gave up.
        # The word for weeks inside a question ("कितने हफ्तों तक देना होगा?", take 2, 30 Nov) is not her answer about
        # the schedule; it made the question look answered, and it went unanswered.
        asking = text.endswith("?") or re.match(r"^(?:kya\b|क्या)", text, re.IGNORECASE)
        if _QUESTION.search(text) and not _CANT.search(text) and (asking or all(
            v.status == "grey" for f, v in graded.items() if f != "frequency" or self.target == "frequency"
        )):
            line, source = fixed_answer(text, self.loan), "fixed"
            # Only standalone questions without figures are eligible. Do not
            # send a possible fact answer, a private report or the transcript.
            if (not line and not self.synthetic and self.check_topic_attempts < 2
                    and not self.extra_money_reported and not parse_numbers(text)
                    and not re.search(r"@|\d|password|\b(?:pin|otp)\b", text, re.I)
                    and all(v.status == "grey" for v in graded.values())):
                self.check_topic_attempts += 1
                line, source = self._answer(text)
            if line:
                self.ledger.append("answered", question=text, source=source)
                self._say(line)
            else:
                self.questions.append(text)
                self.ledger.append("question_for_lender", text=text)
                self._say(lines.noted_for_lender())
            if self.target:
                self._ask(self._check_prompt(self.target))
            return
        if (self.target and not _CANT.search(text) and all(v.status == "grey" for v in graded.values())
                and not parse_numbers(text)):
            # A pause or greeting gives no evidence about her understanding. Keep the last real answer.
            self.unclear += 1
            if self.unclear < MAX_UNCLEAR:
                self._ask_again()
            else:
                self.unanswered.add(self.target)
                self.unclear = 0
                label_hi, label_en = lines.FACT_LABEL[self.target]
                self._case("CALLBACK", f"no usable answer about {label_en}")
                self._say(lines.unclear(label_hi, label_en))
                self._next()
            return
        self.unclear = 0
        if self.target and _CANT.search(text) and graded.get(self.target, Verdict(self.target, "grey")).status == "grey":
            self._soften = lines.no_pressure()
        self._check_heard_week(graded)
        revised = False
        for fact, v in graded.items():
            # A volunteered contradiction reopens a previous green. Leave first recall
            # and the existing repair budget intact. Never reopen an exhausted check.
            previous = self.verdicts[fact].status
            if previous == "green" and v.status in ("red", "amber"):
                self._fact(v)
                revised = True
            elif (
                fact == self.target or previous not in ("green", "unclear")
                or (previous == v.status == "green" and v.said != self.verdicts[fact].said)
            ):
                # Keep a volunteered change between rounded and exact visible in the latest check.
                self._fact(v)
        rounded = self._read_back_rounded(graded)
        if not rounded and not revised and self.target and self.verdicts[self.target].status == "green":
            self._say(lines.well_done(self.praised))
            self.praised += 1
        self._next()

    def _next(self) -> None:
        for fact in FACTS:
            v = self.verdicts[fact]
            if v.status in ("green", "unclear") or fact in self.unanswered:
                continue
            if v.status == "grey" and fact not in self.asked:
                self.asked.add(fact)
                self.target = fact
                self._ask(self._check_prompt(fact))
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
                self._ask(lines.RECHECK[fact])
                return
            self._fact(Verdict(fact, "unclear", v.said, v.quote, "still not clear after two explanations"))
            label_hi, label_en = lines.FACT_LABEL[fact]
            self._case("CALLBACK", f"explain {label_en} again by phone")
            self._say(lines.unclear(label_hi, label_en))
        self.target = None
        self._state("alone")
        self._ask(lines.alone_check())

    def _on_alone(self, text: str) -> None:
        if _confirmed_alone(text):
            self.private_asked = True
            self._state("private")
            self._ask(lines.private_check())
        elif (_SOMEONE_NEAR.search(text) or _LATER.search(text) or _LATER_SHORT.search(text)
              or _PRIVACY_DOUBT.search(text) or yes_no(text) is not None):
            self._private_later("privacy was not confirmed")
        else:
            self._unclear(lines.alone_retry())

    def _private_later(self, why: str) -> None:
        """Never ask 'did anyone take money?' with the field officer or family listening; ask in private later."""
        self.private_asked = False
        interrupted = self.state == "private"
        self.ledger.append("private_interrupted" if interrupted else "private_skipped", reason=why)
        outcome = "interrupted" if interrupted else "skipped"
        self._case("CALLBACK", f"Private check {outcome} ({why}). Ask her when she is on her own.")
        self._say(lines.private_later())
        self._to_final_consent()

    def _on_private(self, text: str) -> None:
        answer = _private_answer(text)
        if answer is None:
            self._unclear(lines.private_explain() if _QUESTION.search(text) else lines.didnt_catch())
            return
        if answer:
            self._say(lines.private_yes())
            if _THREAT.search(text):
                self._say(lines.threat_is_wrong())
            if _GIFT.search(text):
                self._say(lines.no_gifts())
        else:
            if self.extra_money_reported is None:
                self.extra_money_reported = False
            self._say(lines.private_no())
        self._to_final_consent()

    def _to_final_consent(self) -> None:
        self._state("final_consent")
        if self.choice_pressured:
            self._ask(lines.own_words_consent())
        else:
            self._ask(lines.private_finish() if self.private_asked is False else lines.consent())

    def _read_terms(self) -> None:
        self.ledger.append("terms_read_back")
        self._say(guide.summary(self.loan))
        self._ask_again()

    def _remember_pressure(self, text: str) -> None:
        if not self.choice_pressured:
            self.choice_pressured = True
            self.ledger.append("coached", words=text)
            self._case("CALLBACK", "check for a free choice in private before any other action")

    def _protect_choice(self, text: str) -> None:
        """Offer refusal or time, but never clear a pressure report on the same call."""
        first = not self.choice_pressured
        self._remember_pressure(text)
        t = _NOT_A_NO.sub(" ", text)
        explicit_no = _REFUSE.search(t) or _NEGATED_DECISION.search(t) or _DECLINE_START.search(t)
        if explicit_no or (not first and consent_answer(text) is False):
            self._decide("declined", text, lines.declined())
        elif _DEFER.search(t):
            self._decide("deferred", text, lines.deferred())
        elif first and not self.consent_rechecked:
            self._ask(lines.own_words_consent())
        else:
            self._decide("not_given", text, lines.coached_exit())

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
            if _REFUSE.search(t) or _DECLINE_START.search(t) or _NEGATED_DECISION.search(t) or _CLOSING_NO.search(t):
                self._decide("declined", text, lines.declined())
            else:
                self._decide("deferred", text, lines.affordability_hold())
            return
        agreed = consent_answer(text)
        if agreed is None and _RESIGNED.search(text) and _YES.search(text):
            agreed = True  # "Not really, but I don't have a choice, so yes": the reluctance check below takes it
        if agreed is None and (_QUESTION.search(text) or is_repeat_request(text)):
            # On the Hindi retest (30 Nov) "हाँ... सहमत हूँ लेकिन एक और बार बताओगे?" and "इससे अच्छा कोई loan होगा
            # क्या?" both got "sorry, I did not understand", and the third answer was a tired "चलो छोड़ो... सहमत हूँ".
            # Consent must never be what is left after her questions go unanswered: answer, then ask again.
            line, source = self._answer(text)
            if line:
                self.ledger.append("answered", question=text, source=source)
            else:
                self.questions.append(text)
                self.ledger.append("question_for_lender", text=text)
                line = lines.noted_for_lender()
            self._say(_joined(lines.i_hear_you(), line) if _UPSET.search(text) else line)
            self._ask(lines.consent_again())
            return
        if agreed is False:
            self._decide("declined", text, lines.declined())
            return
        if _LISTENING.search(text) and not _EXPLICIT_AGREEMENT.search(text):
            self.ledger.append("listening_not_consent", words=text)
            self._unclear(lines.consent_again())
            return
        personal = _personal_choice(text)
        pause = _CHOICE_PAUSE.fullmatch(text.strip(" .,!।")) is not None
        if agreed is None and not personal:
            self.unresolved_choice |= not pause
            self._unclear(lines.didnt_catch())
            return
        if _RESIGNED.search(text) or (_CONDITION.search(text) and not personal) or _UPSET.search(text):
            # "चलो छोड़ो जाने दो। सहमत हूँ" was sealed on the Hindi retest (30 Nov). A tired, forced or conditional yes is
            # asked once more with "no is fine too"; if it comes back the same, nothing is sealed.
            if not self.consent_rechecked:
                self.consent_rechecked = True
                self.unresolved_choice |= bool(_CONDITION.search(text))
                self.ledger.append("consent_rechecked", words=text)
                self._say(lines.free_to_say_no())
            else:
                self._case("CALLBACK", "she agreed only reluctantly or with a condition; a person should talk to her")
                self._decide("not_given", text, lines.not_sure_yet())
            return
        if not personal:
            self.unresolved_choice |= not pause
            self._unclear(lines.consent_again())
            return
        if self.unresolved_choice:
            self._case("CALLBACK", "a previous statement or condition needs clarification")
            self.ledger.append("agreement_withheld")
            self._decide("not_given", text, lines.not_sure_yet())
            return
        # Keep her own words in the private ledger. A portable yes would hide
        # an outstanding safety check or an unconfirmed repayment condition.
        if (self.private_asked is not True or self.extra_money_reported is not False
                or any(unpriced_question(question) for question in self.questions)):
            self.ledger.append("agreement_withheld")
            self._decide("not_given", text, lines.not_sure_yet())
            return
        self._decide("given", text, lines.sealed(bool(self.questions)))

    def _decide(self, value: str, words: str, line: dict) -> None:
        self.consent = value
        self.ledger.append("consent", value=value, words=words)
        if self.private_asked is not False and not self.choice_pressured:
            self._say(lines.recap(self.loan))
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
        elif self.state == "alone":
            self._private_later("it was not clear whether she was alone")
        else:
            self._say(again)

    def _finish(self) -> None:
        self._state("done")
        # The summary goes into the chain too, so the score and the facts are sealed, not only the log.
        self.ledger.append("summary", **self.summary())
        self.ledger.append("session_end")
        record = self.record()
        try:
            receipt = receipts.issue(record, self.loan, synthetic=self.synthetic)
        except Exception:  # noqa: BLE001 - an optional signing failure cannot discard a refusal
            logging.getLogger(__name__).warning("Receipt unavailable. The session record is still sealed.")
            receipt = None
        self._out.append({"type": "record", "record": record, "receipt": receipt})
        if not self.synthetic:
            try:
                records.add(record, **self.meta)
            except Exception:  # noqa: BLE001 - reporting must not block the closing response
                logging.getLogger(__name__).warning("Review queue unavailable. The session record is still sealed.")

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
