"""The number-word filter stops numbers in free narrative, not everyday words that share a root."""

import pytest

from app.story import NUMBER_WORDS

EVERYDAY = [
    "Откройте дверь",
    "у двери",
    "Дверца сундука",
    "восторженно",
    "Восход солнца",
    "на восток",
    "Шестерёнка",
    "шестерёнки крутятся",
    "шестерня",
    "Моя семья",
    "семьи",
    "семена",
    "семечко",
    "Бірақ есік жабық",
    "бірақ",
    "Жетістік!",
    "жетіп келді",
    "Жүзу керек",
    "жүзіңдер",
    "Алтын сандық",
    "бірге",
    "бірдей",
    "үшін",
]
NUMBERS = [
    "две пиццы",
    "три друга",
    "трое",
    "одна",
    "семь гномов",
    "семи",
    "восемь",
    "восьмой",
    "шесть",
    "шестой",
    "бір",
    "бірден",
    "үш",
    "үшеуміз",
    "үшінші",
    "жеті",
    "жетінші",
    "жүз",
    "жүзінші",
    "алты",
    "алтыншы",
    "сто",
    "екі",
]


@pytest.mark.parametrize("text", EVERYDAY)
def test_everyday_words_are_not_numbers(text):
    assert NUMBER_WORDS.search(text) is None


@pytest.mark.parametrize("text", NUMBERS)
def test_numbers_are_still_caught(text):
    assert NUMBER_WORDS.search(text) is not None


def test_a_retry_explains_the_broken_rule():
    import json

    from app.worker import with_feedback

    prompt = with_feedback(
        json.dumps({"task": "x"}), "story_application_validation:kk.panels[1].text:no_number_words"
    )
    rejected = json.loads(prompt)["previous_attempt_rejected"]
    assert "үшеуміз" in rejected["how_to_fix"]
    assert (
        "how_to_fix"
        not in json.loads(with_feedback(json.dumps({"task": "x"}), "other:rule"))[
            "previous_attempt_rejected"
        ]
    )
