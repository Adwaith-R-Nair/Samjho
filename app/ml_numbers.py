"""Whole Malayalam answers for the two built-in statements.

The pilot asks for one fact at a time. A recognised amount inside a longer,
unrecognised answer is never evidence. No guessing from the size of a number.
"""

import re
import unicodedata

from app.numwords import english_words


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFC", text).lower()
    text = text.translate(str.maketrans("൦൧൨൩൪൫൬൭൮൯", "0123456789"))
    # Older keyboards spell chillu letters with a joiner.
    for old, new in (("ന്‍", "ൻ"), ("ല്‍", "ൽ"), ("ര്‍", "ർ"), ("ണ്‍", "ൺ"), ("ള്‍", "ൾ")):
        text = text.replace(old, new)
    return " ".join(text.split()).rstrip(" .!।")


# Native spelling first, then common variants. Cover the spoken statement,
# component amounts and familiar rounded figures. Digits work for other sums.
_WORDS = {
    50: "അമ്പത്",
    52: "അമ്പത്തിരണ്ട്",
    400: "നാനൂറ്",
    590: "അഞ്ഞൂറ്റി തൊണ്ണൂറ്",
    600: "അറുനൂറ്",
    685: "അറുനൂറ്റി എൺപത്തിയഞ്ച്",
    1000: "ആയിരം",
    1095: "ആയിരത്തി തൊണ്ണൂറ്റിയഞ്ച്",
    1100: "ആയിരത്തി നൂറ്",
    1500: "ആയിരത്തി അഞ്ഞൂറ്",
    1590: "ആയിരത്തി അഞ്ഞൂറ്റി തൊണ്ണൂറ്",
    1600: "ആയിരത്തി അറുനൂറ്",
    29000: "ഇരുപത്തൊമ്പതിനായിരം",
    30000: "മുപ്പതിനായിരം",
    34250: "മുപ്പത്തിനാലായിരത്തി ഇരുനൂറ്റി അമ്പത്",
    48000: "നാൽപ്പത്തിയെട്ടായിരം",
    48410: "നാൽപ്പത്തിയെട്ടായിരത്തി നാനൂറ്റി പത്ത്",
    50000: "അമ്പതിനായിരം",
    56000: "അമ്പത്താറായിരം",
    56940: "അമ്പത്താറായിരത്തി തൊള്ളായിരത്തി നാൽപ്പത്",
    57000: "അമ്പത്തേഴായിരം",
}


def words(value: int) -> str:
    return _WORDS[value]


# Allow common spellings of the same number. No fuzzy matching or extraction
# of a plausible substring from a longer answer. Spaces between *words* are
# optional, as Malayalam often joins a number into one compound.
_ALIASES = {
    400: ("നാനൂറു", "naanooru"),
    590: ("anjootti thonnooru",),
    600: ("arunooru",),
    685: ("അറുനൂറ്റിയെൺപത്തിയഞ്ച്", "അറുനൂറ്റി എൺപത്തഞ്ച്",
          "arunooti enpathi anchu", "arunooti enpathanchu"),
    1000: ("ഒരായിരം", "ഒരു ആയിരം", "aayiram", "oraayiram", "oru aayiram"),
    1095: ("ആയിരത്തി തൊണ്ണൂറ്റഞ്ച്", "aayirathi thonnootti anchu", "ayirathi thonnoottanchu"),
    1100: ("ആയിരത്തൊരുനൂറ്", "aayirathi nooru"),
    1500: ("ആയിരത്തഞ്ഞൂറ്", "ഒന്നര ആയിരം", "onnarayiram", "ayirathi anjooru"),
    1590: ("ആയിരത്തഞ്ഞൂറ്റി തൊണ്ണൂറ്", "ayirathi anjootti thonnooru"),
    1600: ("ആയിരത്തറുനൂറ്", "ayirathi arunooru"),
    29000: ("ഇരുപത്തിയൊമ്പതിനായിരം", "ഇരുപത്തി ഒമ്പതിനായിരം", "ഇരുപത്തി ഒമ്പത് ആയിരം",
            "irupathombathinayiram", "irupathi ombathinayiram", "irupathi ompathu ayiram"),
    30000: ("മുപ്പത് ആയിരം", "muppathinayiram", "muppathu ayiram"),
    34250: ("മുപ്പത്തിനാലായിരത്തിരുനൂറ്റി അമ്പത്", "മുപ്പത്തി നാല് ആയിരത്തി ഇരുനൂറ്റി അമ്പത്",
            "മുപ്പത്തിനാലായിരം ഇരുനൂറ്റി അമ്പത്", "muppathinalayirathi irunooti ambathu",
            "muppathinalayiram irunooti ambathu", "muppathi nalu ayirathi irunooti ambathu"),
    48000: ("നാൽപ്പത്തി എട്ട് ആയിരം", "nalpathiyettayiram", "nalpathi ettayiram"),
    48410: ("നാൽപ്പത്തിയെട്ടായിരം നാനൂറ്റി പത്ത്", "നാൽപ്പത്തി എട്ട് ആയിരത്തി നാനൂറ്റി പത്ത്",
            "nalpathiyettayirathi nanootti pathu", "nalpathiyettayiram nanootti pathu",
            "nalpathi ettayirathi nanootti pathu", "nalpathettayirathi nanootti pathu",
            "nalpathi ettu ayirathi nanootti pathu"),
    50000: ("അമ്പത് ആയിരം", "ambathinayiram", "ambathu ayiram"),
    56000: ("അമ്പത്തി ആറ് ആയിരം", "ambatharayiram", "ambathi arayiram"),
    56940: ("അമ്പത്താറായിരം തൊള്ളായിരത്തി നാൽപ്പത്", "അമ്പത്തി ആറ് ആയിരത്തി തൊള്ളായിരത്തി നാൽപ്പത്",
            "ambatharayirathi thollayirathi nalpathu", "ambatharayiram thollayirathi nalpathu",
            "ambathi arayirathi thollayirathi nalpathu", "ambathiyarayirathi thollayirathi nalpathu",
            "ambathi aaru ayirathi thollayirathi nalpathu"),
    57000: ("അമ്പത്തിയേഴായിരം", "ambathezhaayiram"),
}


def _spelling(name: str) -> str:
    name = name.replace(" ", "")
    if name.isascii():
        name = name.replace("nch", "nj").replace("th", "t").replace("mp", "mb").replace("np", "mb")
        return re.sub(r"([aotnpl])\1", r"\1", name).removesuffix("u")
    for variant, standard in (
        ("നാല്പ", "നാൽപ"), ("നാൽപ്പ", "നാൽപ"), ("അൻപ", "അമ്പ"), ("ഒൻപ", "ഒമ്പ"), ("ൊൻപ", "ൊമ്പ"),
        ("ത്തിഎട്ട", "ത്തിയെട്ട"), ("ത്തെട്ട", "ത്തിയെട്ട"), ("ത്തിയാറ", "ത്താറ"), ("ത്തിആറ", "ത്താറ"),
        ("ത്തിഅഞ്ച", "ത്തിയഞ്ച"), ("റ്റിഅഞ്ച", "റ്റിയഞ്ച"), ("അഞ്ചൂ", "അഞ്ഞൂ"),
        ("റുന്നൂ", "റുനൂ"), ("രുന്നൂ", "രുനൂ"), ("റ്റിപ്പത്ത്", "റ്റിപത്ത്"), ("ത്തിത്തൊ", "ത്തിതൊ"),
        ("റ്റിത്തൊ", "റ്റിതൊ"), ("റ്റിയമ്പ", "റ്റിഅമ്പ"),
    ):
        name = name.replace(variant, standard)
    return name.removesuffix("ു").removesuffix("്")


_SPOKEN = {
    _spelling(name): n for n, default in _WORDS.items() for name in (default, *_ALIASES.get(n, ()))
}
_ENGLISH = {english_words(n).replace("-", " "): n for n in _WORDS}

_PREFIX = {
    "cash_in_hand": (r"(?:(?:എനിക്ക്|enikku|enikk) )?(?:(?:കൈയിൽ|കയ്യിൽ|കയ്യില്|കൈയ്യിൽ)\.?|"
                     r"കിട്ടുന്നത്|കിട്ടുക|ka[yi]y?il|kittunnath|cash in hand|i get)"),
    "deductions": r"(?:കുറയ്ക്കുന്നത്|കുറയുന്നത്|പിടിക്കുന്നത്|കിഴിവ്|പിടിത്തം|pidikkunnathu?|deductions?|cut)",
    "instalment": r"(?:തവണ|തവണത്തുക|ഓരോ ആഴ്ചയും|ആഴ്ചതോറും|ആഴ്ചയിൽ|ആഴ്ചയിലെ തവണ|ഇഎംഐ|emi|weekly|every week|a+zh?chayil)",
    "total": r"(?:ആകെ|മൊത്തം|ആകെ തിരികെ|ആകെ തിരിച്ചടയ്ക്കുന്നത്|a+ke|mot+ham|total|in total)",
}
_SUFFIX = {
    "cash_in_hand": r"(?:കിട്ടും|കിട്ടുന്നത്|ലഭിക്കും|കൈയിൽ കിട്ടും|കയ്യിൽ കിട്ടും|kittum|kayyil kittum)",
    "deductions": r"(?:പിടിക്കും|കുറയ്ക്കും|കുറയും|pidikkum|kuraykkum)",
    "instalment": r"(?:അടയ്ക്കണം|അടക്കണം|അടയ്ക്കും|ആഴ്ചതോറും|ഓരോ ആഴ്ചയും|adakkanam|weekly|every week)",
    "total": r"(?:തിരിച്ചടയ്ക്കണം|തിരിച്ചടക്കണം|തിരിച്ചു കൊടുക്കണം|thirichadakkanam|in total)",
}
_PERIOD = {
    "weekly": (r"(?:ആഴ്ച ?തോറും|ആഴ്ചയിൽ(?: ഒരിക്കൽ)?|എല്ലാ ആഴ്ചയും|ഓരോ ആഴ്ചയും|ആഴ്ചയിലൊരിക്കൽ|"
               r"ആഴ്ചയിൽ ഒരുതവണ|ആഴ്ചയ്ക്കൊരിക്കൽ|(?:ഏഴ്|7) ദിവസത്തിലൊരിക്കൽ|വാരത്തിൽ ഒരിക്കൽ|"
               r"(?:ella |oro )?a+zh?cha(?:yil(?: orik+al)?|yum|thorum|yilorik+al)|"
               r"weekly|every week|once a week|every 7 days)"),
    "monthly": r"മാസത്തിൽ(?: ഒരിക്കൽ)?|മാസംതോറും|എല്ലാ മാസവും|ഓരോ മാസവും|ma+sat+h?il|monthly|every month",
    "daily": r"ദിവസവും|ദിവസേന|divasavum|daily|every day",
    "fortnightly": r"രണ്ടാഴ്ചയിലൊരിക്കൽ|രണ്ടാഴ്ച കൂടുമ്പോൾ|fortnightly|every two weeks",
}


def parse_fact(text: str, fact: str, *, require_label: bool = False) -> int | str | None:
    """Only accept an entire statement about the fact being checked."""
    text = normalize(text)
    if fact == "frequency":
        return next((period for period, pattern in _PERIOD.items() if re.fullmatch(pattern, text)), None)
    rest = re.sub("^" + _PREFIX[fact] + r" +", "", text)
    rest = re.sub(" +" + _SUFFIX[fact] + "$", "", rest)
    if require_label and text == rest:
        return None
    rest = re.sub(r"^(?:₹|rs\.?) *", "", rest)
    # Speech recognition can put a stop before the unit ("48410. രൂപ.").
    # Consume it only with the unit. Never join digits across punctuation.
    rest = re.sub(r"(?:(?<=[0-9])\.)? *(?:രൂപ(?:യാണ്| ആണ്)?|rupees?|r[ou]+pa|rs)$", "", rest)
    if re.fullmatch(r"[0-9]{1,8}|[0-9]{1,2},[0-9]{3}", rest):
        return int(rest.replace(",", ""))
    # STT can keep the Malayalam joining syllable on a digit thousand
    # ("1000ത്തി. 95"). Without that syllable two amounts stay ambiguous.
    mixed = re.fullmatch(r"([1-9][0-9]?),?000ത്തി\.? ([1-9][0-9]{0,2})", rest)
    if mixed:
        return int(mixed[1]) * 1000 + int(mixed[2])
    if rest.replace("-", " ") in _ENGLISH:
        return _ENGLISH[rest.replace("-", " ")]
    if not re.fullmatch(r"[a-z ഀ-ൿ]{1,100}", rest):
        return None
    return _SPOKEN.get(_spelling(rest))
