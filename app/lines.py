"""Everything Samjho says, in Hindi (Devanagari, for the voice) and English (for subtitles and English mode).

Amounts are written as words in Hindi so the voice reads them the way people say them. Every line is built
from the loan, so a different Key Fact Statement changes the words without changing the code.
"""

from app.loan import Loan
from app.numwords import hindi_words, rupees_en, rupees_hi


def L(hi: str, en: str) -> dict:
    return {"hi": hi, "en": en}


def intro(recording: bool = False) -> dict:
    if recording:
        privacy_hi = "यह बातचीत आपकी इजाज़त से डेमो के लिए रिकॉर्ड हो रही है; आप कभी भी रुकवा सकती हैं।"
        privacy_en = "With your permission, this conversation is being recorded for a demo; you can stop it at any time."
    else:
        # Not "this conversation is private": the audio goes to speech services and the lender (field review, 30 Nov).
        privacy_hi = "यह बातचीत सिर्फ़ इस लोन की जाँच के लिए है और लेंडर के पास रहेगी। ना कहने से आपका कोई नुकसान नहीं होगा, और आप कभी भी 'बंद कीजिए' बोल सकती हैं।"
        privacy_en = "This conversation is only to check this loan, and the lender keeps it. Saying no costs you nothing, and you can say 'stop' at any time."
    return L(
        "नमस्ते, मैं समझो हूँ। मैं आपके लोन की बातें आसान भाषा में समझाऊँगी, फिर आपसे आपके शब्दों में सुनूँगी कि आपने क्या समझा। "
        f"{privacy_hi} क्या शुरू करें? हाँ या ना बोलिए।",
        "Hello, I am Samjho. I will explain your loan simply, then hear in your own words what you understood. "
        f"{privacy_en} Shall we start? Say yes or no.",
    )


def explain(loan: Loan) -> list[dict]:
    return [
        L(
            f"आपका लोन {rupees_hi(loan.sanctioned)} का है। इसमें से {rupees_hi(loan.processing_fee)} फीस और "
            f"{rupees_hi(loan.insurance)} बीमा पहले ही कट जाएगा। इसलिए आपके हाथ में {rupees_hi(loan.cash_in_hand)} आएँगे।",
            f"Your loan is {rupees_en(loan.sanctioned)}. A fee of {rupees_en(loan.processing_fee)} and insurance of "
            f"{rupees_en(loan.insurance)} are cut first, so {rupees_en(loan.cash_in_hand)} reaches your hand.",
        ),
        L(
            f"आपको हर हफ्ते, महीने में नहीं, हर हफ्ते {rupees_hi(loan.instalment)} भरने हैं, {hindi_words(loan.instalments)} हफ्ते तक।",
            f"You pay {rupees_en(loan.instalment)} every week, not every month, for {loan.instalments} weeks.",
        ),
        L(
            f"कुल मिलाकर आप {rupees_hi(loan.total_repayable)} वापस करेंगी।",
            f"In total you will repay {rupees_en(loan.total_repayable)}.",
        ),
        L(
            "कोई सवाल हो तो अभी पूछिए। नहीं तो 'आगे' बोलिए।",
            "Ask any question now. Otherwise say 'next'.",
        ),
    ]


def faq(loan: Loan) -> list[tuple[str, dict]]:
    """Keyword patterns and fixed answers. Unknown questions are passed to the lender, never guessed."""
    return [
        (
            r"bi+ma|bee?ma|insurance|बीमा",
            # What it covers comes from the loan's own terms; with no cover stated, only the cost is given.
            L(
                f"बीमा इसलिए है कि {loan.insurance_cover[0]}। इसका खर्च {rupees_hi(loan.insurance)} है।",
                f"The insurance is there so that {loan.insurance_cover[1]}. It costs {rupees_en(loan.insurance)}.",
            )
            if loan.insurance_cover
            else L(
                f"बीमे का खर्च {rupees_hi(loan.insurance)} है, जो लोन से पहले कटता है। यह किस चीज़ को कवर करता है, यह लेंडर बताएगा; मैंने आपका सवाल नोट कर लिया है।",
                f"The insurance costs {rupees_en(loan.insurance)}, cut before you get the loan. What it covers, the lender will tell you; I have noted your question.",
            ),
        ),
        (
            r"fee|fees|processing|फीस|चार्ज|charge",
            L(
                f"{rupees_hi(loan.processing_fee)} लोन बनाने की फीस है। यह शुरू में कटती है और वापस नहीं मिलती।",
                f"{rupees_en(loan.processing_fee)} is the processing fee. It is cut at the start and is not returned.",
            ),
        ),
        (
            # Asked first because it carries the fear behind "what if I can't pay": on a friend's test call (29 Nov)
            # "agar maine yeh loan nahi diya to ... gunda bhejenge?" got "the lender will answer" and she gave up.
            (
                r"gunda|gunde|goon|recovery|vasooli|wasooli|dhamka|daraa|dara ?ke|zabardasti|kheench|uthaa|agent|"
                r"गुंडा|गुंडे|वसूली|धमका|डरा|ज़बरदस्ती|जबरदस्ती|खींच|उठा ले|एजेंट"
            ),
            L(
                "कोई भी आपको डरा-धमका नहीं सकता, न घर आकर परेशान कर सकता है। RBI के नियमों में लेंडर और उसके एजेंट को इज़्ज़त से "
                "और सही समय पर ही बात करनी होती है। ऐसा कभी हो, तो लेंडर के शिकायत अधिकारी को बताइए; फील्ड अफ़सर को नहीं।",
                "No one may threaten you or harass you at home. Under RBI rules the lender and its agents must speak to you "
                "politely and only at reasonable hours. If it ever happens, tell the lender's grievance officer, not the field officer.",
            ),
        ),
        (
            r"byaj|byaaj|interest|apr|compound|ब्याज|सूद|चक्रवृद्धि",
            L(
                f"इस लोन का सालाना खर्च लगभग {hindi_words(round(loan.apr_percent))} प्रतिशत है। इसीलिए {rupees_hi(loan.sanctioned)} के बदले {rupees_hi(loan.total_repayable)} लौटाने हैं।",
                f"The yearly cost of this loan is about {loan.apr_percent} percent. That is why you repay {rupees_en(loan.total_repayable)} for {rupees_en(loan.sanctioned)}.",
            ),
        ),
        (
            (
                r"late|der|chhut|chut|miss|na bhar|nahi bhar|nahi lauta|nahi chuka|nahi diya|chuka nahi|default|"
                r"देर|छूट|नहीं लौटा|नहीं चुका|नहीं भर|नहीं दिया|ना भर"
            ),
            missed_payment(),
        ),
    ]


def missed_payment() -> dict:
    return L(
        "किस्त छूट जाए तो देर का शुल्क लग सकता है और आपका रिकॉर्ड खराब हो सकता है। मुश्किल हो तो पहले ही लेंडर को बताइए।",
        "If you miss an instalment, a late charge may apply and your credit record can suffer. Tell the lender early if it gets hard.",
    )


def weekly_not_monthly(loan: Loan) -> dict:
    """'monthly kitna dena hai?', 'is it every week or every month?' (simulator, 30 Nov)."""
    per_month = round(loan.instalment * loan.instalments / 12)
    return L(
        f"यह किस्त हर हफ्ते भरनी है, महीने में नहीं: हर हफ्ते {rupees_hi(loan.instalment)}, {hindi_words(loan.instalments)} हफ्ते तक। "
        f"महीने के हिसाब से देखें तो यह लगभग {rupees_hi(per_month)} महीना बनता है।",
        f"It is paid every week, not every month: {rupees_en(loan.instalment)} every week for {loan.instalments} weeks. "
        f"Counted by the month, that is about {rupees_en(per_month)} a month.",
    )


def where_to_pay() -> dict:
    return L(
        "किस्त कहाँ और किसे जमा करनी है, यह लेंडर आपको लिखकर बताएगा; मैंने आपका सवाल लिख लिया है। हर बार रसीद ज़रूर लीजिए, "
        "और किसी को भी बिना रसीद पैसे मत दीजिए।",
        "Where and to whom you pay, the lender will tell you in writing; I have noted your question. Always take a receipt, "
        "and never give anyone money without one.",
    )


def recap(loan: Loan) -> dict:
    """Every ending of the final question leaves her the three numbers and where to complain (Gemini and the field
    review, 30 Nov). A call she stops, or one that drops, ends without it."""
    return L(
        f"याद रखिए: हाथ में {rupees_hi(loan.cash_in_hand)}, हर हफ्ते {rupees_hi(loan.instalment)}, कुल {rupees_hi(loan.total_repayable)}। "
        "कोई भी शिकायत हो तो लेंडर के शिकायत अधिकारी से बात कीजिए, फील्ड अफ़सर से नहीं।",
        f"Remember: {rupees_en(loan.cash_in_hand)} in your hand, {rupees_en(loan.instalment)} every week, "
        f"{rupees_en(loan.total_repayable)} in total. For any complaint, speak to the lender's grievance officer, not the field officer.",
    )


def sure_again() -> dict:
    return L("ज़रूर, फिर से: ", "Of course, again: ")


def private_explain() -> dict:
    """'kya matlab? kaun se paise?': the private question in plainer words."""
    return L(
        "मतलब, क्या इस लोन के लिए किसी ने आपसे अलग से पैसे माँगे, जैसे फ़ाइल चार्ज या चाय-पानी? या कोई ऐसा वादा किया जो इस "
        "लोन में नहीं है, जैसे कोई तोहफ़ा? हाँ या ना बोलिए।",
        "I mean: did anyone ask you for extra money for this loan, like a file charge or tea money? Or promise you something "
        "that is not part of this loan, like a gift? Say yes or no.",
    )


def noted_for_lender() -> dict:
    return L(
        "इसका पक्का जवाब लेंडर देगा, मैंने आपका सवाल लिख लिया है।",
        "The lender will give you an exact answer to this; I have noted your question.",
    )


def move_on() -> dict:
    return L("अच्छे सवाल थे। चलिए, अब आगे बढ़ते हैं।", "Good questions. Let us move on now.")


def ask_more() -> dict:
    return L("कोई और सवाल? नहीं तो 'आगे' बोलिए।", "Any other question? Otherwise say 'next'.")


def teachback() -> dict:
    return L(
        # Not "your daughter": not everyone has one, and it can sound like talking down (Gemini and the field review).
        "अब आपकी बारी। सोचिए आप घर में किसी अपने को यह लोन समझा रही हैं। अपने शब्दों में, जैसे भी आए, बताइए: "
        "हाथ में कितने पैसे आएँगे, कितना और कितनी बार भरना है, और कुल कितना लौटाना है।",
        "Now your turn. Imagine you are explaining this loan to someone close to you at home. In your own words, however "
        "it comes: how much reaches your hand, how much you pay and how often, and how much you repay in total.",
    )


PROBE = {
    "cash_in_hand": L("हाथ में कितने रुपये आएँगे?", "How much money will reach your hand?"),
    "deductions": L("लोन मिलने से पहले कितने रुपये कटेंगे?", "How much is cut before you get the loan?"),
    "instalment": L("हर किस्त कितने रुपये की है?", "How much is each instalment?"),
    "frequency": L("किस्त कितने दिन में भरनी है, हर हफ्ते या हर महीने?", "How often do you pay, every week or every month?"),
    "total": L("कुल मिलाकर कितने रुपये लौटाने हैं?", "How much do you repay in total?"),
}

RECHECK = {
    "cash_in_hand": L("मान लीजिए आज लोन मिल गया। घर ले जाने के लिए कितने रुपये होंगे?", "Say the loan arrives today. How much do you take home?"),
    "deductions": L("फीस और बीमा मिलाकर कितने रुपये कटेंगे?", "Fee and insurance together, how much is cut?"),
    "instalment": L("हर बार जमा करते समय कितने रुपये देने होंगे?", "Each time you deposit, how much do you pay?"),
    "frequency": L("अगर इस सोमवार किस्त भरी, तो अगली किस्त कब भरनी है?", "If you pay this Monday, when is the next instalment due?"),
    "total": L("पूरा लोन खत्म होने तक आप कुल कितने रुपये दे चुकी होंगी?", "By the end of the loan, how much will you have paid in all?"),
}


def repair(loan: Loan, fact: str, quote: str, reason: str) -> dict:
    said_hi = f"आपने कहा '{quote}'। " if quote else ""
    said_en = f"You said '{quote}'. " if quote else ""
    if reason == "unclear word, confirm":
        return L(f"{said_hi}एक बार फिर, साफ़-साफ़ बोलिए।", f"{said_en}Please say it once more, clearly.")
    text = {
        "cash_in_hand": L(
            f"ध्यान दीजिए: {rupees_hi(loan.sanctioned)} में से फीस और बीमा मिलाकर {rupees_hi(loan.deductions)} पहले कट जाएँगे, "
            f"इसलिए हाथ में {rupees_hi(loan.cash_in_hand)} आएँगे।",
            f"Note: from {rupees_en(loan.sanctioned)}, fee and insurance of {rupees_en(loan.deductions)} are cut first, "
            f"so {rupees_en(loan.cash_in_hand)} reaches your hand.",
        ),
        "deductions": L(
            f"फीस {rupees_hi(loan.processing_fee)} और बीमा {rupees_hi(loan.insurance)}, दोनों मिलाकर {rupees_hi(loan.deductions)} कटेंगे।",
            f"Fee {rupees_en(loan.processing_fee)} and insurance {rupees_en(loan.insurance)}: {rupees_en(loan.deductions)} in all is cut.",
        ),
        "instalment": L(
            f"हर किस्त {rupees_hi(loan.instalment)} की है।",
            f"Each instalment is {rupees_en(loan.instalment)}.",
        ),
        "frequency": L(
            f"यह किस्त हर महीने नहीं, हर हफ्ते भरनी है। {hindi_words(loan.instalments)} बार।",
            f"This is paid every week, not every month. {loan.instalments} times.",
        ),
        "total": L(
            f"आप {rupees_hi(loan.sanctioned)} लेकर कुल {rupees_hi(loan.total_repayable)} लौटाएँगी, यानी "
            f"{rupees_hi(loan.total_repayable - loan.sanctioned)} ज़्यादा।",
            f"You take {rupees_en(loan.sanctioned)} and repay {rupees_en(loan.total_repayable)} in total, "
            f"{rupees_en(loan.total_repayable - loan.sanctioned)} more.",
        ),
    }[fact]
    return L(said_hi + text["hi"], said_en + text["en"])


def praise(n_right: int, n_total: int) -> dict:
    if n_right == n_total:
        return L("वाह, बहुत बढ़िया! आपने सब कुछ सही समझा।", "Wonderful, very good! You understood all of it.")
    if not n_right:  # "baaki" (the rest) makes no sense when nothing was right yet
        return L("कोई बात नहीं, मैं एक-एक करके समझाती हूँ।", "That's all right, let me go through it one by one.")
    # No score read aloud: an adult explaining her own loan is not sitting an exam (field review, 30 Nov).
    if n_right * 2 < n_total:
        return L(
            "अच्छा! कुछ बातें आपने सही समझीं। बाकी मैं एक-एक करके पक्की कर लेती हूँ।",
            "Good! You have some of it right. Let me go through the rest with you one by one.",
        )
    return L(
        "बहुत अच्छे! ज़्यादातर बातें आपने सही समझीं। बाकी मैं एक-एक करके पक्की कर लेती हूँ।",
        "Very good! You have most of it right. Let me go through the rest with you one by one.",
    )


# Said when an answer in the check is right, so getting it right feels like something (friend's feedback, 30 Nov:
# "it should feel happy, not just question after question"). Rotated so it never sounds like a machine.
_WELL_DONE = (
    ("हाँ, बिल्कुल सही!", "Yes, exactly right!"),
    ("बहुत बढ़िया!", "Very good!"),
    ("हाँ जी, एकदम सही।", "Yes, that's exactly it."),
    ("सही जवाब, बहुत अच्छे!", "Right answer, nicely done!"),
)


def well_done(i: int) -> dict:
    return L(*_WELL_DONE[i % len(_WELL_DONE)])


def almost() -> dict:
    return L("करीब-करीब! ", "Almost! ")


def once_more() -> dict:
    return L("चलिए, एक बार और ध्यान से सुनिए। ", "Let us try once more, listen closely. ")


def no_pressure() -> dict:
    """'आप बताइए, मेरे से गिनती नहीं होती, बहुत मुश्किल है' (friend 1, 29 Nov) got the same line and question again."""
    return L(
        "कोई बात नहीं, यह मुश्किल लगता है, और गिनने की ज़रूरत भी नहीं है। मैं बता देती हूँ, आप बस याद रखिए। ",
        "That is all right, it does feel hard, and you do not need to work it out. I will tell you; just remember it. ",
    )


def i_hear_you() -> dict:
    return L("मैं आपकी बात समझती हूँ, आप सही सवाल उठा रही हैं। ", "I hear you, and you are right to ask. ")


def good_question(i: int) -> dict:
    # Never a "yes" here: "कुल मिलाकर 50,000 देना है क्या?" got "हाँ, ज़रूर।" first, which sounds like yes, 50,000 (take 2).
    return L(*(("अच्छा सवाल। ", "Good question. "), ("पूछना अच्छा है। ", "Glad you asked. "))[i % 2])


def teachback_again() -> dict:
    return L(
        "अब आपकी बारी। अपने शब्दों में, जैसे भी आए, बताइए: हाथ में कितने पैसे आएँगे, कितना और कितनी बार भरना है, और कुल कितना लौटाना है।",
        "Now your turn. In your own words, however it comes: how much reaches your hand, how much you pay and how often, "
        "and how much you repay in total.",
    )


def one_by_one() -> dict:
    """After the third 'say it again': one long explanation is not landing, so go fact by fact (friend 1, 29 Nov)."""
    return L(
        "चलिए, एक-एक बात करके देखते हैं, ऐसे आसान रहेगा। मैं एक छोटा सवाल पूछूँगी, आप बस उसका जवाब दीजिए।",
        "Let us take it one thing at a time, that is easier. I will ask one small question; just answer that.",
    )


def no_gifts() -> dict:
    return L(
        "और नहीं, इस लोन के साथ कोई तोहफ़ा या इनाम नहीं मिलता। जो KFS में लिखा है, बस वही सच है। ऐसा वादा करना गलत है।",
        "And no, no gift or prize comes with this loan. Only what is written in the KFS is true. Promising that is wrong.",
    )


def threat_is_wrong() -> dict:
    return L(
        "किसी को भी आपको धमकाने का हक़ नहीं है; RBI के नियमों में यह साफ़ मना है।",
        "Nobody has the right to threaten you; RBI rules clearly forbid it.",
    )


def unclear(fact_label_hi: str, fact_label_en: str) -> dict:
    return L(
        f"कोई बात नहीं। {fact_label_hi} वाली बात लेंडर का एक व्यक्ति आपको फ़ोन पर फिर से समझाएगा।",
        f"No problem. Someone from the lender will call you to explain the {fact_label_en} again.",
    )


FACT_LABEL = {
    "cash_in_hand": ("हाथ में आने वाले पैसे", "cash in hand"),
    "deductions": ("कटने वाले पैसे", "deductions"),
    "instalment": ("किस्त", "instalment"),
    "frequency": ("किस्त कब भरनी है", "payment schedule"),
    "total": ("कुल वापसी", "total repayment"),
}


def own_words_answer() -> dict:
    return L(
        "मैं आपसे, आपके अपने शब्दों में सुनना चाहती हूँ, किसी और से नहीं। कोई जल्दी नहीं, आप ख़ुद बताइए।",
        "I would like to hear it from you, in your own words, not from anyone else. No hurry; you tell me.",
    )


def alone_check() -> dict:
    """Before the private question: on a shared phone, with the field officer or family near, it is not private."""
    return L(
        "अब एक निजी सवाल आने वाला है। क्या अभी आप अकेली हैं, या कोई पास में है? अकेली हों तो 'हाँ' बोलिए।",
        "A private question is next. Are you alone right now, or is someone near you? If you are alone, say yes.",
    )


def private_later() -> dict:
    return L(
        "कोई बात नहीं। यह सवाल मैं अभी नहीं पूछूँगी। लेंडर का एक व्यक्ति आपसे अकेले में, आपके समय पर, फ़ोन करके पूछेगा।",
        "That is all right. I will not ask it now. A person from the lender will call and ask you when you are on your own.",
    )


def report_heard() -> dict:
    """She mentions a demand for money before the private question ('officer ne 500 rupaye liye'): act on it now."""
    return L(
        "रुकिए, आपने जो बताया वह बहुत ज़रूरी है। यह सीधे लेंडर के शिकायत अधिकारी के पास जाएगा, फील्ड अफ़सर के पास नहीं। "
        "किसी को भी आपसे अलग से पैसे माँगने का हक़ नहीं है।",
        "One moment, what you said is very important. It goes straight to the lender's grievance officer, not the field "
        "officer. Nobody has the right to ask you for extra money.",
    )


def private_check() -> dict:
    return L(
        "अब एक ज़रूरी और निजी सवाल। आपका जवाब फील्ड अफ़सर को नहीं जाएगा। क्या किसी ने आपसे इस लोन के लिए अलग से पैसे माँगे, "
        "या कुछ और वादा किया? हाँ या ना बोलिए।",
        "Now an important, private question. Your answer will not go to the field officer. Did anyone ask you for "
        "extra money for this loan, or promise you something different? Say yes or no.",
    )


def private_yes() -> dict:
    return L(
        "बताने के लिए शुक्रिया। यह बात सीधे लेंडर के शिकायत अधिकारी के पास जाएगी, फील्ड अफ़सर के पास नहीं। लोन आगे बढ़ने से पहले वे आपको खुद फ़ोन करेंगे।",
        "Thank you for telling me. This goes straight to the lender's grievance officer, not the field officer. They will call you before the loan goes ahead.",
    )


def private_no() -> dict:
    return L("ठीक है, शुक्रिया।", "All right, thank you.")


def consent() -> dict:
    return L(
        "क्या आप इन शर्तों पर लोन लेना चाहती हैं? हाँ, नहीं या बाद में बोलिए। रकम फिर सुनने के लिए बोलिए हिसाब सुनाओ।",
        "Do you want this loan on these terms? Say yes, no, or later. To hear the figures again, say recap.",
    )


def consent_again() -> dict:
    return L(
        "तो अब बताइए: क्या आप इन शर्तों पर यह लोन लेना चाहती हैं? अगर हाँ, तो बोलिए: हाँ, मैं समझ गई और सहमत हूँ। नहीं तो ना बोलिए।",
        "So, do you want this loan on these terms? If yes, say: yes, I understand and I agree. If not, say no.",
    )


def sealed(questions_for_lender: bool = False) -> dict:
    """Only promise that questions reach the lender when she left some."""
    if questions_for_lender:
        return L(
            "शुक्रिया। आपकी समझ और आपकी सहमति का रिकॉर्ड बन गया है। आपके सवाल लेंडर तक पहुँचेंगे। नमस्ते।",
            "Thank you. A record of what you understood and your consent has been sealed. Your questions will reach the lender. Goodbye.",
        )
    return L(
        "शुक्रिया। आपकी समझ और आपकी सहमति का रिकॉर्ड बन गया है। नमस्ते।",
        "Thank you. A record of what you understood and your consent has been sealed. Goodbye.",
    )


def declined() -> dict:
    return L(
        "ठीक है। आपने अभी सहमति नहीं दी, यह भी रिकॉर्ड हो गया है। लेंडर आपसे बात करेगा। नमस्ते।",
        "All right. You have not agreed for now, and that is recorded too. The lender will talk to you. Goodbye.",
    )


def not_started() -> dict:
    return L("ठीक है, जब आप तैयार हों तब बात करेंगे। नमस्ते।", "All right, we can talk when you are ready. Goodbye.")


# ---- consent that fails closed: anything short of a free, clear yes is never sealed -----------------------
def deferred() -> dict:
    """'Haan theek hai, lekin pati se poochna padega' or 'let me think': the right answer, recorded as such."""
    return L(
        "बिल्कुल, सोचने का समय लेना ठीक है। अभी कोई सहमति दर्ज नहीं हुई। आप घर पर बात कर लीजिए; लेंडर का एक व्यक्ति आपको फिर फ़ोन करेगा। नमस्ते।",
        "Of course, taking time to think is right. No consent has been recorded. Talk it over at home; a person from the lender will call you again. Goodbye.",
    )


def free_to_say_no() -> dict:
    """Said once when a yes sounds tired, forced or conditional ('chalo chhodo, sahmat hoon', 'majboori hai, haan')."""
    return L(
        "एक बात साफ़ कर लूँ। ना कहना भी बिल्कुल ठीक है, इससे आपका कोई नुकसान नहीं होगा। अगर आप सच में यह लोन चाहती हैं, "
        "तो बोलिए: हाँ, मैं समझ गई और सहमत हूँ। नहीं तो ना बोलिए, या बोलिए कि अभी सोचना है।",
        "Let me be clear about one thing. Saying no is completely fine, and it costs you nothing. If you really want this loan, "
        "say: yes, I understand and I agree. If not, say no, or say you want to think first.",
    )


def not_sure_yet() -> dict:
    return L(
        "ठीक है। लगता है अभी आप पूरी तरह राज़ी नहीं हैं, इसलिए मैं सहमति दर्ज नहीं कर रही। लेंडर का एक व्यक्ति आपसे बात करेगा। नमस्ते।",
        "All right. It sounds like you are not fully sure yet, so I am not recording consent. A person from the lender will talk to you. Goodbye.",
    )


def own_words_consent() -> dict:
    """'Haan bol do madam', 'mere pati keh rahe hain haan bol do': someone else is answering for her."""
    return L(
        "यह फ़ैसला सिर्फ़ आपका है, किसी और के कहने से नहीं। अगर आप ख़ुद यह लोन चाहती हैं, तो अपने शब्दों में बोलिए: "
        "हाँ, मैं समझ गई और सहमत हूँ। नहीं तो ना बोलिए।",
        "This decision is yours alone, not anyone else's. If you yourself want this loan, say it in your own words: "
        "yes, I understand and I agree. If not, say no.",
    )


def coached_exit() -> dict:
    return L(
        "ठीक है। लगता है कोई और आपको जवाब बता रहा है, इसलिए मैं अभी सहमति दर्ज नहीं कर रही। लेंडर का एक व्यक्ति आपसे अकेले में बात करेगा। नमस्ते।",
        "All right. It sounds like someone else is telling you what to say, so I am not recording consent now. "
        "A person from the lender will talk to you on your own. Goodbye.",
    )


def unclear_exit() -> dict:
    """After the same question three times with no usable answer: stop kindly instead of asking forever."""
    return L(
        "माफ़ कीजिए, आज हमारी बात ठीक से नहीं हो पा रही। मैं यहीं रोकती हूँ; लेंडर का एक व्यक्ति आपको फिर फ़ोन करेगा। अभी कोई सहमति दर्ज नहीं हुई है। नमस्ते।",
        "Sorry, we cannot hear each other well today. I will stop here; a person from the lender will call you again. "
        "No consent has been recorded. Goodbye.",
    )


def call_later() -> dict:
    return L("ठीक है, कोई बात नहीं। हम आपको किसी और समय फ़ोन करेंगे। नमस्ते।", "All right, no problem. We will call you at another time. Goodbye.")


_HALF_RULE = (
    "नियम यह है कि घर की सारी किस्तें मिलाकर घर की कमाई के आधे से ज़्यादा नहीं होनी चाहिए।",
    "The rule is that all your household's instalments together should not be more than half of its income.",
)


def affordability_heard() -> dict:
    """'Itna har hafte nahi bhar paungi', '1095 mushkil se bhar paungi': a worry about paying, never a wrong answer."""
    return L(
        "यह बहुत ज़रूरी बात है, बताने के लिए शुक्रिया। मैंने लेंडर के लिए लिख लिया है: वे आपकी कमाई और बाकी किस्तें देखकर आपसे बात करेंगे। "
        + _HALF_RULE[0],
        "That is very important, thank you for telling me. I have noted it for the lender: they will look at your income "
        "and other instalments and talk to you. " + _HALF_RULE[1],
    )


def affordability_hold() -> dict:
    return L(
        "आपने कहा कि किस्त भरना मुश्किल होगा। यह बहुत ज़रूरी है, इसलिए मैं अभी सहमति दर्ज नहीं कर रही। "
        "लेंडर का एक व्यक्ति आपकी कमाई देखकर आपसे बात करेगा। " + _HALF_RULE[0] + " नमस्ते।",
        "You said paying the instalment would be hard. That matters, so I am not recording consent now. "
        "A person from the lender will look at your income and talk to you. " + _HALF_RULE[1] + " Goodbye.",
    )


def didnt_catch() -> dict:
    return L("माफ़ कीजिए, मैं समझ नहीं पाई। एक बार फिर बोलिए।", "Sorry, I did not catch that. Please say it again.")


def still_there(state: str) -> dict:
    """Said after a long silence on the phone: a quiet "next" can be too soft to hear (English self-test, 30 Nov)."""
    if state in ("consent",):
        return L("क्या आप मुझे सुन पा रही हैं? शुरू करें? हाँ या ना बोलिए।", "Can you hear me? Shall we start? Say yes or no.")
    if state == "explain":
        return L(
            "क्या आप सुन रही हैं? कोई सवाल हो तो पूछिए, नहीं तो थोड़ा ज़ोर से 'आगे' बोलिए।",
            "Are you there? Ask a question, or say 'next' a little louder to go on.",
        )
    if state in ("teachback", "check"):
        return L(
            "कोई जल्दी नहीं। अपने शब्दों में बताइए, थोड़ा ज़ोर से बोलिए।",
            "No hurry. Tell me in your own words, a little louder please.",
        )
    if state in ("private", "alone"):
        return L("क्या आप सुन रही हैं? हाँ या ना बोलिए।", "Are you there? Please say yes or no.")
    return L(
        "क्या आप सुन रही हैं? लोन चाहिए तो बोलिए: हाँ, मैं समझ गई और सहमत हूँ। नहीं तो ना बोलिए।",
        "Are you there? If you want the loan, say: yes, I understand and I agree. If not, say no.",
    )


def stopped_for_callback() -> dict:
    return L(
        "माफ़ कीजिए, आपका समय लेने के लिए। मैं यहीं रोक रही हूँ। लेंडर का एक व्यक्ति आपको फ़ोन करके सब समझाएगा और आपके सवालों का जवाब देगा। नमस्ते।",
        "Sorry for taking your time. I will stop here. A person from the lender will call you, explain everything and answer your questions. Goodbye.",
    )


def better_loan(loan: Loan) -> dict:
    """"इससे ज़्यादा अच्छा कोई loan होगा क्या?" (Hindi retest and friend 1): compare, and no costs nothing."""
    return L(
        f"यह फ़ैसला आपका है। दूसरे लेंडर से भी उनका लिखा हुआ KFS माँगिए और कुल लौटाने वाली रकम मिलाइए। "
        f"इस लोन में {rupees_hi(loan.sanctioned)} पर कुल {rupees_hi(loan.total_repayable)} लौटाने हैं। "
        f"अभी ना कहने में आपका कोई नुकसान नहीं है।",
        f"That is your choice. Ask any other lender for their written KFS and compare the total you repay. "
        f"On this loan you repay {rupees_en(loan.total_repayable)} for {rupees_en(loan.sanctioned)}. "
        f"Saying no now costs you nothing.",
    )


def longer_plan(loan: Loan) -> dict:
    """A longer plan or a smaller instalment (friend 1, 29 Nov: "किस्त plan जो भी है उसे बढ़ाना पड़ेगा")."""
    # RBI's 2022 microfinance rules: the repayment schedule should suit the borrower, and there is no prepayment penalty.
    # "The lender decides" was wrong (field review, 30 Nov).
    return L(
        f"आप लेंडर से अपनी कमाई के हिसाब से किस्त या समय बदलने को कह सकती हैं, यह आपका हक़ है; मैंने आपकी यह बात लेंडर के लिए "
        f"लिख ली है। एक बात ध्यान रखिए: ज़्यादा हफ्तों में किस्त छोटी होगी, पर कुल ब्याज ज़्यादा लगेगा। अभी के लोन में "
        f"{hindi_words(loan.instalments)} हफ्ते हैं। और समय से पहले पूरा लोन चुकाने पर कोई जुर्माना नहीं है।",
        f"You can ask the lender for an instalment or a length that suits your income; that is your right, and I have noted "
        f"it for the lender. Remember: more weeks means a smaller instalment but more interest in total. This loan runs "
        f"{loan.instalments} weeks. And there is no penalty for paying it off early.",
    )


def how_total_is_made(loan: Loan) -> dict:
    extra = loan.total_repayable - loan.sanctioned
    return L(
        f"{hindi_words(loan.instalments)} हफ्ते, हर हफ्ते {rupees_hi(loan.instalment)}: कुल {rupees_hi(loan.total_repayable)}। "
        f"यह लोन के {rupees_hi(loan.sanctioned)} से {rupees_hi(extra)} ज़्यादा है। यह ज़्यादा पैसा ब्याज है, "
        f"सालाना लगभग {hindi_words(round(loan.apr_percent))} प्रतिशत।",
        f"{loan.instalments} weekly instalments of {rupees_en(loan.instalment)} make {rupees_en(loan.total_repayable)}. "
        f"That is {rupees_en(extra)} more than the {rupees_en(loan.sanctioned)} loan; the extra is the interest, "
        f"about {loan.apr_percent} percent a year.",
    )


def what_is_amount(loan: Loan, value: int) -> dict | None:
    """'1590 kya hota hai?': what one of the loan's own amounts means. None for a number the loan does not have."""
    meaning = {
        loan.sanctioned: (
            (
                f"{rupees_hi(loan.sanctioned)} आपके लोन की पूरी रकम है। पर यह पूरी हाथ में नहीं आती: हाथ में {rupees_hi(loan.cash_in_hand)} "
                f"आते हैं, क्योंकि {rupees_hi(loan.deductions)} पहले कट जाते हैं।"
            ),
            (
                f"{rupees_en(loan.sanctioned)} is the full loan. Not all of it reaches your hand: {rupees_en(loan.cash_in_hand)} does, "
                f"because {rupees_en(loan.deductions)} is cut first."
            ),
        ),
        loan.deductions: (
            f"{rupees_hi(loan.deductions)} वो पैसे हैं जो लोन मिलने से पहले कटते हैं: {rupees_hi(loan.processing_fee)} फीस और {rupees_hi(loan.insurance)} बीमा।",
            f"{rupees_en(loan.deductions)} is what is cut before you get the loan: {rupees_en(loan.processing_fee)} fee and {rupees_en(loan.insurance)} insurance.",
        ),
        loan.cash_in_hand: (
            f"{rupees_hi(loan.cash_in_hand)} वो पैसे हैं जो सच में आपके हाथ में आएँगे।",
            f"{rupees_en(loan.cash_in_hand)} is what actually reaches your hand.",
        ),
        loan.instalment: (
            f"{rupees_hi(loan.instalment)} आपकी हर हफ्ते की किस्त है।",
            f"{rupees_en(loan.instalment)} is your instalment, every week.",
        ),
        loan.total_repayable: (
            f"{rupees_hi(loan.total_repayable)} वो कुल रकम है जो आप पूरे लोन में वापस देंगी।",
            f"{rupees_en(loan.total_repayable)} is the total you repay over the whole loan.",
        ),
        loan.insurance: (
            f"{rupees_hi(loan.insurance)} बीमे का खर्च है, जो शुरू में कटता है।",
            f"{rupees_en(loan.insurance)} is the insurance, cut at the start.",
        ),
        loan.processing_fee: (
            f"{rupees_hi(loan.processing_fee)} लोन बनाने की फीस है, जो शुरू में कटती है।",
            f"{rupees_en(loan.processing_fee)} is the processing fee, cut at the start.",
        ),
    }.get(value)
    return L(*meaning) if meaning else None


def numbers_in_english_ok() -> dict:
    return L(
        "ठीक है, अब मैं सारे पैसे English में बोलूँगी। फिर से सुनिए।",
        "All right, I will say every amount in English now. Listen again.",
    )


def ask_to_start_again() -> dict:
    """Before anything has started, a confused reply gets the question again, plainly."""
    return L(
        "माफ़ कीजिए, शायद आवाज़ साफ़ नहीं आई। मैं समझो हूँ, आपका लोन समझाने के लिए फ़ोन किया है। क्या शुरू करें? हाँ या ना बोलिए।",
        "Sorry, the line may not have been clear. I am Samjho, calling to explain your loan. Shall we start? Say yes or no.",
    )
