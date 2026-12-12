"""A two-turn exercise with invented budgets, independent of the consent check."""
from app.loan import SAMPLE_LOAN, SECOND_LOAN, Loan
from app.numwords import english_words, hindi_words

STAGES = ("first", "second", "done")
START = {"test me", "test me please", "try a month", "सवाल पूछो", "सवाल पूछिए", "sawal pucho",
         "sawaal poocho", "ചോദ്യം ചോദിക്കൂ", "ചോദ്യം ചോദിക്കു"}
_ENOUGH = {"enough", "it's enough", "it is enough", "it covers it", "it will cover it", "i have enough",
           "yes i have enough", "yes, i have enough", "पूरे होंगे", "पूरे हैं", "काफी है",
           "काफ़ी है", "पूरे", "kaafi hai", "kafi hai", "തികയും"}
_SHORT = {"short", "i'm short", "not enough", "it is short", "it won't cover it", "it is not enough",
          "i fall short", "i am short", "i will be short", "i would fall short", "i will fall short", "it falls short",
          "कम", "कम है", "कम पड़ेंगे", "कम पड़ेंगे।", "kam hai", "kam padenge", "തികയില്ല"}
_HELP = {"show me", "show me how", "i don't know", "not sure", "explain", "समझाओ", "पता नहीं",
         "samjhao", "അറിയില്ല", "പറയൂ"}

# These are the only values spoken in the Malayalam beta exercise.
_ML = {4: "നാല്", 5: "അഞ്ച്", 4500: "നാലായിരത്തി അഞ്ഞൂറ്", 3000: "മൂവായിരം",
       1095: "ആയിരത്തി തൊണ്ണൂറ്റിയഞ്ച്", 685: "അറുനൂറ്റി എൺപത്തിയഞ്ച്",
       4380: "നാലായിരത്തി മുന്നൂറ്റി എൺപത്", 5475: "അയ്യായിരത്തി നാനൂറ്റി എഴുപത്തിയഞ്ച്",
       2740: "രണ്ടായിരത്തി എഴുനൂറ്റി നാൽപ്പത്", 3425: "മൂവായിരത്തി നാനൂറ്റി ഇരുപത്തിയഞ്ച്",
       120: "നൂറ്റി ഇരുപത്", 975: "തൊള്ളായിരത്തി എഴുപത്തിയഞ്ച്",
       260: "ഇരുനൂറ്റി അറുപത്", 425: "നാനൂറ്റി ഇരുപത്തിയഞ്ച്"}


def prediction(text: str) -> str | None:
    clean = text.replace("’", "'")
    if clean in _ENOUGH:
        return "enough"
    if clean in _SHORT:
        return "short"
    return "help" if clean in _HELP else None


def exercise(loan: Loan, stage: str, guess: str = "help") -> tuple[dict, dict]:
    if stage not in STAGES or (loan is not SAMPLE_LOAN and loan is not SECOND_LOAN):
        raise ValueError("Use a practice month with one of the two examples.")
    budget, first = (4500, 4) if loan is SAMPLE_LOAN else (3000, 5)
    due = {"first": first, "second": 9 - first, "done": 0}[stage]
    data = {"stage": stage, "due": due, "budget": budget}
    spoken = {}
    for lang, words in (("en", english_words), ("hi", hindi_words), ("ml", _ML.__getitem__)):
        pot, weekly = words(budget), words(loan.instalment)
        if stage == "first":
            intro = {
                "en": f"Imagine you have {pot} rupees after essentials. One payment is {weekly} rupees.",
                "hi": f"मान लीजिए ज़रूरी खर्च के बाद {pot} रुपये बचे। एक किस्त {weekly} रुपये है।",
                "ml": f"ചെലവ് കഴിഞ്ഞ് {pot} രൂപ ബാക്കിയെന്ന് കരുതൂ. ഒരു തവണ {weekly} രൂപ.",
            }
        else:
            previous = first if stage == "second" else 9 - first
            total = loan.instalment * previous
            balance = budget - total
            expected = "enough" if balance >= 0 else "short"
            result = "explained" if guess == "help" else "matched" if guess == expected else "revisit"
            data.update(previous=previous, balance=balance, result=result)
            count, cost, gap = words(previous), words(total), words(abs(balance))
            intro = {
                "en": f"{count.capitalize()} payments cost {cost} rupees. You would have {gap} rupees left."
                      if balance >= 0 else f"{count.capitalize()} payments cost {cost} rupees. You would be {gap} rupees short.",
                "hi": f"{count} किस्तें कुल {cost} रुपये। {gap} रुपये " + ("बचेंगे।" if balance >= 0 else "कम पड़ेंगे।"),
                "ml": f"{count} തവണ ആകെ {cost} രൂപ. {gap} രൂപ " + ("ബാക്കി വരും." if balance >= 0 else "കുറവാണ്."),
            }
        if due:
            n = words(due)
            next_line = {
                "en": f"With {n} payments this month, is {pot} enough? Say I have enough, I fall short, or show me.",
                "hi": f"इस महीने {n} किस्तें हों तो {pot} रुपये पूरे हैं या कम? बोलिए पूरे, कम या समझाओ।",
                "ml": f"ഈ മാസം {n} തവണ അടയ്ക്കാൻ {pot} രൂപ തികയുമോ? തികയും, തികയില്ല, അല്ലെങ്കിൽ അറിയില്ല എന്ന് പറയൂ.",
            }
        else:
            next_line = {
                "en": "Same weekly payment, different month. Count the due dates before deciding.",
                "hi": "हफ्ते की किस्त वही है। फ़ैसले से पहले उस महीने की तारीखें गिनिए।",
                "ml": "ആഴ്ചത്തുക മാറിയില്ല. തീരുമാനിക്കും മുൻപ് ആ മാസത്തെ അടവ് തീയതികൾ എണ്ണുക.",
            }
        spoken[lang] = intro[lang] + " " + next_line[lang]
    return data, spoken
