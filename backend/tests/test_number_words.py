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


@pytest.mark.parametrize(
    ("text", "lang", "fixed"),
    [
        ("Aruna, смотри!", "ru", "Аруна, смотри!"),
        ("Pifik бізге көмектеседі", "kk", "Пифик бізге көмектеседі"),
        ("бiз келдiк", "kk", "біз келдік"),  # Latin i inside Kazakh words
        ("Пoмoги", "ru", "Помоги"),  # Latin o inside a Russian word
        ("Look cottages", "kk", "Look cottages"),  # real Latin words stay, to be rejected
    ],
)
def test_latin_look_alikes_and_cast_names_are_mended(text, lang, fixed):
    from app.story import cyrillic_fixes

    assert cyrillic_fixes(text, lang) == fixed


@pytest.mark.parametrize(
    "text",
    [
        "Однажды утром",
        "поделим одинаково",
        "біреу келді",
        "бірдеңе бар",
        "біраз күттік",
        "бірнеше дос",
    ],
)
def test_everyday_one_words_are_allowed(text):
    assert NUMBER_WORDS.search(text) is None


@pytest.mark.parametrize(
    ("text", "names", "left"),
    [
        ("Аруна: Смотри, сугробы!", (), "Смотри, сугробы!"),
        ("Ақтөс: Мына жерде қорап!", ("Ақтөс",), "Мына жерде қорап!"),
        ("Смотри: там ящик!", (), "Смотри: там ящик!"),  # not a speaker
        ("Ура!", (), "Ура!"),
    ],
)
def test_a_line_loses_its_speaker_name(text, names, left):
    from app.story import LATIN_CAST, without_speaker_prefix

    known = {n.casefold() for n in (*LATIN_CAST.values(), *names)}
    assert without_speaker_prefix(text, known) == left


def test_russian_he_is_not_kazakh_ten():
    from app.story import StoryRuleError, validate_narrative

    validate_narrative("Он нашёл тропинку к избушке.", "ru.panels[0].text")
    validate_narrative("Он улыбнулся.", "boss_design.ru.farewell")
    with pytest.raises(StoryRuleError):
        validate_narrative("Бізде он алма бар.", "kk.panels[0].text")


@pytest.mark.parametrize("text", ["пятно на карте", "за трибунами", "біргеміз!", "бірге жүрейік"])
def test_more_everyday_words(text):
    assert NUMBER_WORDS.search(text) is None


def test_pyatnadtsat_is_still_a_number():
    assert NUMBER_WORDS.search("пятнадцать") is not None


def test_hero_ids_in_text_become_names():
    from app.problems import Problem
    from app.story import LIVE_SCENES, trust_server_fields

    raw = {
        "ru": {"title": "custom1 и лес", "panels": [{"text": "custom1 нашёл след"}] * 6},
    }
    fixed = trust_server_fields(raw, Problem(("2",), 3), LIVE_SCENES, aliases={"custom1": "Снежок"})
    assert fixed["ru"]["title"] == "Снежок и лес"
    assert fixed["ru"]["panels"][0]["text"] == "Снежок нашёл след"


@pytest.mark.parametrize(
    "text",
    [
        "бір нәрсе күтіп тұр",
        "Бір күні біз",
        "ойымызды біріктірейік",
        "біріккен команда",
        "бірігейік",
    ],
)
def test_kazakh_article_bir_and_unite_are_not_numbers(text):
    assert NUMBER_WORDS.search(text) is None


@pytest.mark.parametrize(
    "text", ["бір бөтелке", "бір алма", "Бес дос", "Пять друзей", "бутылка одна"]
)
def test_counts_in_dialogue_are_still_numbers(text):
    assert NUMBER_WORDS.search(text) is not None


@pytest.mark.parametrize("text", ["Бір-бірімізге көмектесейік", "Достар бір-біріне көмектесті"])
def test_kazakh_each_other_is_not_a_number(text):
    assert NUMBER_WORDS.search(text) is None


@pytest.mark.parametrize(
    ("text", "fixed"), [("Аман болыңдар, dоstар.", "Аман болыңдар, достар."), ("оtыру", "отыру")]
)
def test_latin_slips_inside_kazakh_words_are_read_by_sound(text, fixed):
    from app.story import cyrillic_fixes

    assert cyrillic_fixes(text, "kk") == fixed


def test_dana_in_latin_becomes_cyrillic():
    from app.story import cyrillic_fixes

    assert cyrillic_fixes("Dana: Вот она!", "ru") == "Дана: Вот она!"


def test_bir_jerden_is_not_a_number():
    assert NUMBER_WORDS.search("бәрін бір жерден бөлейік") is None
