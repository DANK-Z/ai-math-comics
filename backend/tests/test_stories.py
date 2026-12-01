"""Word-problem drills: answers of every story type, levels, storage and both languages."""

from fractions import Fraction

import pytest

from app.practice import STEPPED_TOPICS, TOPICS, answer_format, check, from_stored, make_problem
from app.stories import LEVELS, STORY_TOPICS, TEMPLATES, StoryProblem


def story(kind: str, *values: str) -> StoryProblem:
    return StoryProblem(kind, values)


def test_known_answers():
    assert story("fence-part", "3", "6").expected == Fraction(1, 2)
    assert story("robots-time", "4", "6").expected == Fraction(12, 5)
    assert story("buses-meet", "10", "15").expected == 6
    assert story("pipes-second", "10/3", "5").expected == 10
    assert story("diggers-three", "10", "12", "15").expected == 4
    assert story("library-part", "48", "3/8").expected == 18
    assert story("trip-left", "160", "4/5").expected == 32
    assert story("book-whole", "18", "2/3").expected == 27
    assert story("park-rest", "140", "1/5", "3/4").expected == 28
    assert story("hay-dry", "28", "1/3").expected == 42
    assert story("road-left", "1/2", "1/3").expected == Fraction(1, 6)
    assert story("homework-less", "1/5", "1/6").expected == Fraction(7, 30)
    assert story("boat-against", "28 5/6", "2 2/3").expected == Fraction(157, 6)
    assert story("rope-left", "10 3/5", "8 1/6", "1").expected == Fraction(43, 30)
    assert story("apples-price", "450", "6.5").expected == 2925
    assert story("cyclists-meet", "16.2", "17", "1.5").expected == Fraction("49.8")
    assert story("race-left", "325", "0.4", "0.2").expected == 130


def test_prompts_use_the_numbers_and_both_languages():
    p = story("boat-against", "28 5/6", "2 2/3")
    assert "28 5/6" in p.prompt("ru") and "Иртыш" in p.prompt("ru")
    assert "Ертіс" in p.prompt("kk") and "2 2/3" in p.prompt("kk")
    decimals = story("bike-path", "14.6", "5.5")
    assert "14,6 км/ч" in decimals.prompt("ru") and "5,5 сағатта" in decimals.prompt("kk")
    # Mixed numbers, improper fractions and decimals are all accepted.
    assert check(story("robots-time", "4", "6"), "2 2/5") == "correct"
    assert check(story("robots-time", "4", "6"), "12/5") == "correct"
    assert check(story("robots-time", "4", "6"), "2,4") == "correct"


@pytest.mark.parametrize("topic", STORY_TOPICS)
def test_generated_problems_are_sound(topic):
    assert topic in TOPICS and topic in STEPPED_TOPICS
    for level in ("basic", "intermediate", "advanced"):
        for _ in range(300):
            problem = make_problem(topic, 5, level)
            assert problem.kind in LEVELS[topic][level]
            restored = from_stored(problem.stored())
            assert restored.expected == problem.expected
            assert restored.prompt("kk") == problem.prompt("kk")
            answer = problem.expected
            assert answer > 0
            hint = TEMPLATES[problem.kind].hint
            if hint == "whole":
                assert answer.denominator == 1
            if hint == "decimal":
                assert 10**6 % answer.denominator == 0
            if hint == "fraction":
                assert answer.denominator <= 36


def test_answer_formats():
    assert answer_format("jointwork") == "fraction"
    assert answer_format("fractionstory") == "fraction"
    assert answer_format("fractionof") == "whole-number"
    assert answer_format("decimalstory") == "decimal"
