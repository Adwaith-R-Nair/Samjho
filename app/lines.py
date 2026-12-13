"""Everything Samjho says, in Hindi (Devanagari, for the voice) and English (for subtitles and English mode).

Amounts are written as words in Hindi so the voice reads them the way people say them. Every line is built
from the loan, so a different Key Fact Statement changes the words without changing the code.
"""

from decimal import Decimal

from app.loan import Loan
from app.numwords import hindi_words, rupees_en, rupees_hi


def L(hi: str, en: str) -> dict:
    return {"hi": hi, "en": en}


def intro(recording: bool = False) -> dict:
    notice_hi = "आपकी इजाज़त से यह बातचीत डेमो के लिए रिकॉर्ड हो रही है। " if recording else ""
    notice_en = "With your permission, this conversation is being recorded for a demo. " if recording else ""
    return L(
        f"नमस्ते, मैं समझो हूँ। {notice_hi}यह लोन सिर्फ़ एक उदाहरण है। मैं समझाऊँगी, फिर आप अपने शब्दों में बताइए। "
        "आपके जवाब डेमो में दिख सकते हैं। निजी जानकारी मत बताइए। आप मना कर सकती हैं या कभी भी 'बंद कीजिए' बोल सकती हैं। क्या शुरू करें? हाँ या ना बोलिए।",
        f"Hello, I am Samjho. {notice_en}I will explain a sample loan, then listen to you describe it in your own words. "
        "Your replies may appear in the demo. Leave out personal details. You can say no or stop at any time. "
        "Shall we start? Say yes or no.",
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
    """Keyword patterns and fixed answers. Flag missing terms without promising a reply."""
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
                f"बीमे के {rupees_hi(loan.insurance)} पहले कटते हैं। इस उदाहरण में सिर्फ़ खर्च लिखा है। लेंडर से पूछिए कि बीमा क्या कवर करता है।",
                f"The insurance costs {rupees_en(loan.insurance)}, taken off at the start. "
                "This example only gives the cost. Ask the lender what it covers.",
            ),
        ),
        (
            r"\bfees?\b|processing|फीस|चार्ज|charge",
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
                f"इस लोन का सालाना खर्च, ए पी आर, {_spoken_apr(loan)[1]} प्रतिशत है। ब्याज की अलग दर नहीं दी गई है। {rupees_hi(loan.sanctioned)} के बदले कुल {rupees_hi(loan.total_repayable)} लौटाने हैं।",
                f"The yearly cost of this loan, its APR, is {loan.apr_percent} percent. A separate interest rate is not listed. You repay {rupees_en(loan.total_repayable)} for {rupees_en(loan.sanctioned)}.",
            ),
        ),
        (
            (
                r"\b(?:late|der|deri)\b|chhut|chut|\bmiss(?:ed|ing|es)?\b|na bhar|nahi bhar|nahi lauta|nahi chuka|nahi diya|chuka nahi|default|"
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
        "इस उदाहरण में भुगतान की जगह नहीं लिखी है। लेंडर से लिखकर लीजिए कि किस्त कहाँ और किसे देनी है। हर बार रसीद ज़रूर लीजिए।",
        "This example has no payment instructions. Ask the lender for written details of where and whom to pay. "
        "Always take a receipt.",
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
        "मैंने आपका सवाल डेमो में लिख लिया है। यह लेंडर को नहीं भेजा गया है। जवाब के लिए उनसे सीधे पूछिए।",
        "I have noted your question in the demo. It has not been sent to a lender. Please ask the lender directly.",
    )


def move_on() -> dict:
    return L("अच्छे सवाल थे। चलिए, अब आगे बढ़ते हैं।", "Good questions. Let us move on now.")


def ask_more() -> dict:
    return L("कोई और सवाल? नहीं तो 'आगे' बोलिए।", "Any other question? Otherwise say 'next'.")


def teachback() -> dict:
    return L(
        "अब आपकी बारी। अपने शब्दों में बताइए। हाथ में कितना आएगा? कितना कटेगा? "
        "कितना और कितनी बार भरेंगी? कुल कितना लौटाएँगी? चाहें तो बोलिए, एक एक करके।",
        "Now your turn. In your own words, how much do you receive? How much is taken out? "
        "How much do you pay, how often and how much in total? Or say 'one at a time'.",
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


def exact_amounts(loan: Loan, facts: list[str]) -> dict:
    """Read back only the rounded figures, in one short turn from the statement."""
    terms = {
        "cash_in_hand": L(f"आपको {rupees_hi(loan.cash_in_hand)} मिलेंगे।",
                          f"You receive {rupees_en(loan.cash_in_hand)}."),
        "deductions": L(f"कुल {rupees_hi(loan.deductions)} कटेंगे।",
                        f"Deductions total {rupees_en(loan.deductions)}."),
        "instalment": L(f"हर किस्त {rupees_hi(loan.instalment)} की है।",
                        f"Each instalment is {rupees_en(loan.instalment)}."),
        "total": L(f"आप कुल {rupees_hi(loan.total_repayable)} लौटाएँगी।",
                   f"You repay {rupees_en(loan.total_repayable)} in total."),
    }
    return L("लगभग सही। सही रकम सुनिए। " + " ".join(terms[f]["hi"] for f in facts),
             "Almost correct. " + " ".join(terms[f]["en"] for f in facts))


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
        "अब आपकी बारी। जितना याद है उतना बताइए। चाहें तो बोलिए, एक एक करके।",
        "Now your turn. Tell me what you remember, or say 'one at a time'.",
    )


def one_by_one() -> dict:
    """Switch on request or after three repeats of the full explanation."""
    return L(
        "ठीक है, एक बार में एक छोटा सवाल।",
        "All right, one thing at a time.",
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
        f"कोई बात नहीं। {fact_label_hi} वाली बात फिर से समझाने की ज़रूरत है। मैंने इसे डेमो में लिख लिया है।",
        f"That's all right. I have noted in the demo that the {fact_label_en} needs another explanation.",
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


def alone_retry() -> dict:
    return L(
        "क्या अभी आप अकेली हैं? अकेली हैं तो हाँ कहिए। कोई पास है तो नहीं कहिए।",
        "Are you alone right now? Say yes if you are alone, or no if someone is nearby.",
    )


def private_finish() -> dict:
    """Do not announce sensitive details, request agreement or offer a read-back on a shared phone."""
    return L(
        "अभी सहमति दर्ज नहीं होगी। मना करने के लिए 'नहीं' या समय लेने के लिए 'बाद में' बोलिए।",
        "No agreement will be recorded here. Say no to decline, or later to take more time.",
    )


def private_later() -> dict:
    return L(
        "कोई बात नहीं। मैं यह सवाल अभी नहीं पूछूँगी। आप चाहें तो 'बंद कीजिए' बोल सकती हैं।",
        "That is all right. I will not ask it now. You can say 'stop' if you like.",
    )


def report_heard() -> dict:
    """A review flag in the demo does not file a complaint with a lender."""
    return L(
        "बताने के लिए शुक्रिया। इस डेमो से शिकायत नहीं भेजी जा सकती। जब आपको सुरक्षित लगे, लेंडर के शिकायत अधिकारी से सीधे बात कीजिए।",
        "Thank you for telling me. This demo cannot send a complaint. "
        "When it is safe, speak directly to the lender's grievance officer.",
    )


def private_check() -> dict:
    return L(
        "अब एक निजी सवाल। कोई नाम मत बताइए। क्या किसी ने आपसे इस लोन के लिए अलग से पैसे माँगे, "
        "या कुछ और वादा किया? हाँ या ना बोलिए।",
        "Please leave out names. Did anyone ask you for extra money for this loan, "
        "or promise you something different? Say yes or no.",
    )


def private_yes() -> dict:
    return report_heard()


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
    """The demo records replies and a choice. Questions stay in the record."""
    if questions_for_lender:
        return L(
            "शुक्रिया। डेमो में आपके जवाब और फ़ैसला दर्ज हो गए हैं। आपके सवाल लेंडर को नहीं भेजे गए हैं। उनसे सीधे पूछिए। नमस्ते।",
            "Thank you. Your replies and decision are sealed in the demo. Your questions were not sent to a lender. "
            "Please ask the lender directly. Goodbye.",
        )
    return L(
        "शुक्रिया। डेमो में आपके जवाब और फ़ैसला दर्ज हो गए हैं। नमस्ते।",
        "Thank you. Your replies and decision are sealed in the demo. Goodbye.",
    )


def declined() -> dict:
    return L(
        "ठीक है। आपने लोन के लिए मना किया है। मैंने आपका फ़ैसला डेमो में दर्ज कर लिया है। नमस्ते।",
        "All right. I have recorded your decision to decline the sample loan. Goodbye.",
    )


def not_started() -> dict:
    return L("ठीक है, यहीं रुकते हैं। नमस्ते।", "All right, we can stop here. Goodbye.")


# ---- consent that fails closed: anything short of a free, clear yes is never sealed -----------------------
def deferred() -> dict:
    """'Haan theek hai, lekin pati se poochna padega' or 'let me think': the right answer, recorded as such."""
    return L(
        "ज़रूर, सोचने के लिए समय लीजिए। कोई सहमति दर्ज नहीं हुई है। नमस्ते।",
        "Of course. Take your time to think. No consent has been recorded. Goodbye.",
    )


def free_to_say_no() -> dict:
    """A tired or conditional reply can be clarified. Explicit pressure has a separate exit."""
    return L(
        "ना कहना भी बिल्कुल ठीक है। आप सोचने के लिए समय भी माँग सकती हैं। क्या आप इन शर्तों पर यह लोन लेना चाहती हैं?",
        "Saying no is completely fine. You can also ask for time to think. Do you want this loan on these terms?",
    )


def not_sure_yet() -> dict:
    return L(
        "अभी फ़ैसला करना ज़रूरी नहीं है। कोई सहमति दर्ज नहीं हुई है। नमस्ते।",
        "You do not have to decide now. No consent has been recorded. Goodbye.",
    )


def own_words_consent() -> dict:
    """'Haan bol do madam', 'mere pati keh rahe hain haan bol do': someone else is answering for her."""
    return L(
        "यह फ़ैसला सिर्फ़ आपका है। अभी सहमति दर्ज नहीं होगी। आप ना कह सकती हैं या समय माँग सकती हैं।",
        "This decision is yours alone. No agreement will be recorded on this call. You can say no or ask for time.",
    )


def coached_exit() -> dict:
    return L(
        "ठीक है। फ़ैसला आपका है। मैं यहीं रुकती हूँ। कोई सहमति दर्ज नहीं हुई है। नमस्ते।",
        "The choice is yours. I will stop here. No consent has been recorded. Goodbye.",
    )


def unclear_exit() -> dict:
    """After the same question three times with no usable answer: stop kindly instead of asking forever."""
    return L(
        "माफ़ कीजिए, मैं ठीक से समझ नहीं पाई। मैं यहीं रुकती हूँ। कोई सहमति दर्ज नहीं हुई है। नमस्ते।",
        "Sorry, I could not understand. I will stop here. No consent has been recorded. Goodbye.",
    )


def call_later() -> dict:
    return L(
        "ठीक है, अभी यहीं रुकते हैं। इस डेमो में दोबारा कॉल तय नहीं होती। नमस्ते।",
        "All right, we can stop here. This demo does not schedule a return call. Goodbye.",
    )


_HALF_RULE = (
    "नियम यह है कि घर की सारी किस्तें मिलाकर घर की कमाई के आधे से ज़्यादा नहीं होनी चाहिए।",
    "The rule is that all your household's instalments together should not be more than half of its income.",
)


def affordability_heard() -> dict:
    """'Itna har hafte nahi bhar paungi', '1095 mushkil se bhar paungi': a worry about paying, never a wrong answer."""
    return L(
        "बताने के लिए शुक्रिया। आपकी चिंता मैंने डेमो में लिख ली है। " + _HALF_RULE[0],
        "Thank you for telling me. I have noted your concern in the demo. " + _HALF_RULE[1],
    )


def affordability_hold() -> dict:
    return L(
        "आपने कहा कि किस्त भरना मुश्किल होगा। मैंने सहमति दर्ज नहीं की है। " + _HALF_RULE[0] + " नमस्ते।",
        "You said paying the instalment would be hard. No consent has been recorded. " + _HALF_RULE[1] + " Goodbye.",
    )


def didnt_catch() -> dict:
    return L("माफ़ कीजिए, मैं समझ नहीं पाई। एक बार फिर बोलिए।", "Sorry, I did not catch that. Please say it again.")


def still_there(state: str) -> dict:
    """Repeat the task. A yes to a presence check could be mistaken for a loan decision."""
    if state == "consent":
        return L("क्या लोन का उदाहरण शुरू करें? हाँ या ना बोलिए।", "Shall we start the sample loan? Say yes or no.")
    if state == "explain":
        return ask_more()
    if state == "teachback":
        return teachback_again()
    if state == "alone":
        return alone_check()
    if state == "private":
        # Someone may have joined since she confirmed she was alone.
        return L(
            "अकेली हों तभी पिछले सवाल का जवाब दीजिए। आप 'बंद कीजिए' भी बोल सकती हैं।",
            "Only answer the last question if you are still alone. You can also say 'stop'.",
        )
    if state == "final_consent":
        return consent()
    return L(
        "कोई जल्दी नहीं। पिछले सवाल का जवाब अपने शब्दों में दीजिए।",
        "Take your time. Please answer the last question in your own words.",
    )


def stopped_for_callback() -> dict:
    return L(
        "ठीक है, मैं यहीं रुकती हूँ। नमस्ते।",
        "All right, I will stop here. Goodbye.",
    )


def better_loan(loan: Loan) -> dict:
    """Suggest comparing the terms without making a recommendation."""
    return L(
        f"यह फ़ैसला आपका है। दूसरे लेंडर से भी उनका लिखा हुआ KFS माँगिए और कुल लौटाने वाली रकम मिलाइए। "
        f"इस लोन में {rupees_hi(loan.sanctioned)} पर कुल {rupees_hi(loan.total_repayable)} लौटाने हैं। "
        "आप मना कर सकती हैं या सोचने के लिए समय माँग सकती हैं।",
        f"That is your choice. Ask any other lender for their written KFS and compare the total you repay. "
        f"On this loan you repay {rupees_en(loan.total_repayable)} for {rupees_en(loan.sanctioned)}. "
        "You can say no or ask for time.",
    )


def longer_plan(loan: Loan) -> dict:
    """A longer plan or a smaller instalment (friend 1, 29 Nov: "किस्त plan जो भी है उसे बढ़ाना पड़ेगा")."""
    # RBI's 2022 microfinance rules: the repayment schedule should suit the borrower, and there is no prepayment penalty.
    # "The lender decides" was wrong (field review, 30 Nov).
    return L(
        f"आप लेंडर से अपनी कमाई के हिसाब से किस्त या समय बदलने को कह सकती हैं। "
        f"एक बात ध्यान रखिए: ज़्यादा हफ्तों में किस्त छोटी होगी, पर कुल ब्याज ज़्यादा लगेगा। अभी के लोन में "
        f"{hindi_words(loan.instalments)} हफ्ते हैं। और समय से पहले पूरा लोन चुकाने पर कोई जुर्माना नहीं है।",
        f"You can ask the lender for a repayment plan that suits your income. "
        f"Usually, more weeks means a smaller instalment but more interest in total. This loan runs "
        f"{loan.instalments} weeks. And there is no penalty for paying it off early.",
    )


def _spoken_apr(loan: Loan) -> tuple[str, str]:
    rate = format(Decimal(str(loan.apr_percent)).normalize(), "f")
    whole, _, fraction = rate.partition(".")
    spoken_rate = hindi_words(int(whole))
    if fraction:
        spoken_rate += " दशमलव " + " ".join(hindi_words(int(d)) for d in fraction)
    return rate, spoken_rate


def borrowing_cost(loan: Loan, *, check_amount: bool = False) -> dict:
    """Explain both comparisons. No interest schedule or component split is supplied."""
    rate, spoken_rate = _spoken_apr(loan)
    above = loan.total_repayable - loan.sanctioned
    gap = loan.total_repayable - loan.cash_in_hand
    hi = "चलिए, सही रकम देखते हैं। " if check_amount else ""
    en = "Let’s check that figure. " if check_amount else ""
    return L(
        hi + "ब्याज उधार लिए पैसे कुछ समय तक इस्तेमाल करने की कीमत है। "
        f"{hindi_words(loan.instalments)} किस्तें, हर किस्त {rupees_hi(loan.instalment)}। "
        f"कुल {rupees_hi(loan.total_repayable)}, यानी {rupees_hi(loan.sanctioned)} के लोन से {rupees_hi(above)} ज़्यादा। यह किस्तों में शामिल है। "
        f"हाथ में {rupees_hi(loan.cash_in_hand)} मिले। उससे फ़र्क {rupees_hi(gap)} है। "
        f"इसमें शुरू में कटे {rupees_hi(loan.deductions)} भी शामिल हैं। "
        f"फीस समेत सालाना लागत, यानी ए पी आर, {spoken_rate} प्रतिशत है। ब्याज की अलग दर नहीं लिखी है।",
        en + "Interest is what the lender charges for letting you borrow now and repay over time. "
        f"{loan.instalments} payments of {rupees_en(loan.instalment)} total {rupees_en(loan.total_repayable)}. "
        f"That’s {rupees_en(above)} above the {rupees_en(loan.sanctioned)} loan, already in the payments. "
        f"You receive {rupees_en(loan.cash_in_hand)}, so the gap from cash received is {rupees_en(gap)}. "
        f"That includes the {rupees_en(loan.deductions)} deducted upfront. "
        f"The APR is {rate} percent, the yearly cost including fees. No separate interest rate is listed.",
    )


def interest_reason(loan: Loan) -> dict:
    return L(
        "ब्याज वह कीमत है जो आप उधार के पैसे कुछ समय तक इस्तेमाल करने के लिए देती हैं। "
        f"आप {rupees_hi(loan.sanctioned)} उधार लेती हैं और किस्तों में कुल {rupees_hi(loan.total_repayable)} लौटाती हैं। "
        f"अंतर {rupees_hi(loan.total_repayable - loan.sanctioned)} है। इसमें कितना ब्याज है, उसका अलग हिसाब नहीं दिया है।",
        "Interest is what you pay to use the lender’s money now and repay it over time. "
        f"You borrow {rupees_en(loan.sanctioned)} and repay {rupees_en(loan.total_repayable)} in instalments. "
        f"The difference is {rupees_en(loan.total_repayable - loan.sanctioned)}. "
        "The statement doesn’t say how much of that is interest.",
    )


def how_total_is_made(loan: Loan) -> dict:
    extra = loan.total_repayable - loan.sanctioned
    rate, spoken_rate = _spoken_apr(loan)
    return L(
        f"{hindi_words(loan.instalments)} हफ्ते, हर हफ्ते {rupees_hi(loan.instalment)}। कुल {rupees_hi(loan.total_repayable)}। "
        f"यह लोन के {rupees_hi(loan.sanctioned)} से {rupees_hi(extra)} ज़्यादा है। "
        f"कागज़ में ए पी आर, यानी लोन की सालाना लागत, {spoken_rate} प्रतिशत लिखी है।",
        f"{loan.instalments} weekly instalments of {rupees_en(loan.instalment)} make {rupees_en(loan.total_repayable)}. "
        f"That is {rupees_en(extra)} more than the {rupees_en(loan.sanctioned)} loan. "
        f"The statement lists the APR, the yearly cost of borrowing, as {rate} percent.",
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
        "माफ़ कीजिए, शायद आवाज़ साफ़ नहीं आई। मैं समझो हूँ। यह लोन सिर्फ़ एक उदाहरण है। क्या शुरू करें? हाँ या ना बोलिए।",
        "Sorry, the line may not have been clear. I am Samjho, here to explain a sample loan. Shall we start? Say yes or no.",
    )
