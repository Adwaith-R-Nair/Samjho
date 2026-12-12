"""Two sample A explanations per fact. Static speech only. No access to the review queue."""

from app.guide import CLIPS, clip_name
from app.loan import SAMPLE_LOAN
from app.numwords import english_words, hindi_words


def scripts(lang: str) -> dict[str, tuple[str, str]]:
    loan = SAMPLE_LOAN
    words = {"hi": hindi_words, "en": english_words}[lang]
    gross, cash, fee, cover, taken, weekly, count, total = map(words, (
        loan.sanctioned, loan.cash_in_hand, loan.processing_fee, loan.insurance,
        loan.deductions, loan.instalment, loan.instalments, loan.total_repayable,
    ))
    if lang == "hi":
        return {
            "cash_in_hand": (
                f"लोन {gross} रुपये का है। {taken} रुपये कटने के बाद आपको {cash} रुपये मिलेंगे।",
                f"आपके हाथ में {cash} रुपये आएँगे। लोन {gross} का है। उसमें से {taken} रुपये पहले कटेंगे।"),
            "deductions": (
                f"फीस {fee} रुपये और बीमा {cover} रुपये है। कुल कटौती {taken} रुपये की है।",
                f"पहले {taken} रुपये कटेंगे। इसमें {fee} रुपये फीस है। बाकी {cover} रुपये बीमा है।"),
            "instalment": (
                f"हर हफ्ते आपको {weekly} रुपये की एक किस्त भरनी है।",
                f"सिर्फ़ एक हफ्ते की बात करें। एक बार में आपको {weekly} रुपये देने हैं।"),
            "frequency": (
                f"आपको {count} हफ्तों तक हर हफ्ते एक किस्त देनी है।",
                f"इस हफ्ते एक किस्त। फिर अगले हफ्ते एक किस्त। ऐसे हर हफ्ते, {count} हफ्तों तक।"),
            "total": (
                f"{weekly} रुपये की {count} किस्तों का कुल भुगतान {total} रुपये है।",
                f"आप कुल {total} रुपये लौटाएँगी। यह रकम कैसे बनी? हर बार {weekly} रुपये, कुल {count} बार।"),
        }
    return {
        "cash_in_hand": (
            f"The loan is {gross} rupees. After deducting {taken} rupees, you receive {cash} rupees.",
            f"You get {cash} rupees in hand. Why less than {gross}? They take off {taken} rupees first."),
        "deductions": (
            f"The fee is {fee} rupees and insurance is {cover} rupees. Total deductions are {taken} rupees.",
            f"They take off {taken} rupees up front. How does that add up? {fee.capitalize()} for the fee, plus {cover} for insurance."),
        "instalment": (
            f"One instalment of {weekly} rupees is due every week.",
            f"Think of just one week. For that one payment, you need {weekly} rupees."),
        "frequency": (
            f"You pay one instalment a week for {count} weeks.",
            f"One payment this week. One the next week. Keep paying once every week for {count} weeks."),
        "total": (
            f"The sum of {count} payments of {weekly} rupees is {total} rupees.",
            f"You pay back {total} rupees in all. How does that add up? {weekly.capitalize()} rupees each time, paid {count} times."),
    }


def bank() -> dict:
    def line(lang: str, text: str) -> dict:
        name = clip_name(lang, text)
        return {"text": text, "audio": "/static/spoken/" + name if (CLIPS / name).is_file() else None}

    return {lang: {fact: [line(lang, text) for text in pair] for fact, pair in scripts(lang).items()}
            for lang in ("en", "hi")}
