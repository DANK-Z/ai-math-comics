# ruff: noqa: E501
"""Word problems for drills, by the types of Abylkasymova's grade 5 textbook (levels A, B, C).

Four topics, each a set of story templates in Russian and Kazakh with our heroes and places:
joint work (§ 30), a fraction of a number and a number by its fraction (§ 29), adding and
subtracting fractions in a story (§ 21–25) and decimals in a story (§ 35–42). The textbook's
own problems are not copied: only the problem types, with our stories and our numbers.

A problem is a template key and its numbers as exact text ("3/8", "2 1/3", "4.5", "12"); the
answer is computed from them with exact fractions, so it never depends on floats.
"""

import secrets
from collections.abc import Callable
from dataclasses import dataclass
from fractions import Fraction

from .schemas import Language

STORY_TOPICS: tuple[str, ...] = ("jointwork", "fractionof", "fractionstory", "decimalstory")


def _pick(low: int, high: int) -> int:
    return low + secrets.randbelow(high - low + 1)


def value(text: str) -> Fraction:
    """«2 1/3», «3/8», «4.5» or «12» as an exact fraction."""
    whole, _, rest = text.strip().rpartition(" ")
    return Fraction(int(whole or 0)) + Fraction(rest)


def frac_text(v: Fraction) -> str:
    """5, 3/8 or 2 1/3 — the way the number is stored and printed in a fraction problem."""
    if v.denominator == 1:
        return str(v.numerator)
    whole, rest = divmod(v.numerator, v.denominator)
    return f"{whole} {rest}/{v.denominator}" if whole else f"{rest}/{v.denominator}"


def dec_text(v: Fraction) -> str:
    """4.5 or 12 — a finite decimal stored with a point (shown with a comma)."""
    if v.denominator == 1:
        return str(v.numerator)
    whole = v.numerator // v.denominator
    rest, digits = v - whole, ""
    while rest and len(digits) < 4:
        rest *= 10
        digit = rest.numerator // rest.denominator
        digits += str(digit)
        rest -= digit
    return f"{whole}.{digits}"


def show(text: str) -> str:
    """Stored number as the student reads it: a decimal comma, fractions as written."""
    return text.replace(".", ",")


HINT = {
    "fraction": {
        "ru": "Ответ запиши числом, дробью или смешанным числом (например 2 2/5).",
        "kk": "Жауапты санмен, бөлшекпен немесе аралас санмен жаз (мысалы 2 2/5).",
    },
    "whole": {"ru": "Ответ запиши целым числом.", "kk": "Жауапты бүтін санмен жаз."},
    "decimal": {
        "ru": "Ответ запиши числом, например 12,5.",
        "kk": "Жауапты санмен жаз, мысалы 12,5.",
    },
}


@dataclass(frozen=True)
class Template:
    topic: str
    answer: Callable[[list[Fraction]], Fraction]
    ru: str
    kk: str
    hint: str  # fraction | whole | decimal


def _together(t: list[Fraction]) -> Fraction:
    return 1 / sum(1 / x for x in t)


TEMPLATES: dict[str, Template] = {
    # ---- joint work (§ 30) ----
    "fence-part": Template(
        "jointwork",
        lambda v: 1 / v[0] + 1 / v[1],
        "Алдияр может покрасить забор у школы за {0} ч, а Аруна — за {1} ч. "
        "Какую часть забора они покрасят за 1 ч, если будут работать вместе?",
        "Алдияр мектеп қоршауын {0} сағатта, ал Аруна {1} сағатта сырлай алады. "
        "Бірге жұмыс істесе, 1 сағатта қоршаудың қандай бөлігін сырлайды?",
        "fraction",
    ),
    "robots-time": Template(
        "jointwork",
        lambda v: _together(v[:2]),
        "Пифик расставит книги в школьной библиотеке за {0} ч, а робот Шестерёнка — за {1} ч. "
        "За сколько часов они расставят все книги, если будут работать вместе?",
        "Пифик мектеп кітапханасындағы кітаптарды {0} сағатта, ал Тетік робот {1} сағатта "
        "орналастырады. Бірге жұмыс істесе, барлық кітапты неше сағатта орналастырады?",
        "fraction",
    ),
    "tractors-time": Template(
        "jointwork",
        lambda v: _together(v[:2]),
        "Первый трактор вспашет поле за {0} ч, второй — за {1} ч. "
        "За сколько часов они вспашут поле, работая вместе?",
        "Бірінші трактор егістікті {0} сағатта, екіншісі {1} сағатта жыртады. "
        "Бірге жұмыс істесе, егістікті неше сағатта жыртады?",
        "fraction",
    ),
    "buses-meet": Template(
        "jointwork",
        lambda v: _together(v[:2]),
        "Автобус проезжает путь от Алматы до Талдыкоргана за {0} ч, а машина — за {1} ч. "
        "Они выехали одновременно навстречу друг другу из этих городов. "
        "Через сколько часов они встретятся?",
        "Автобус Алматыдан Талдықорғанға дейінгі жолды {0} сағатта, ал көлік {1} сағатта "
        "жүріп өтеді. Олар осы қалалардан бір мезгілде бір-біріне қарсы шықты. "
        "Неше сағаттан кейін кездеседі?",
        "fraction",
    ),
    "pipes-second": Template(
        "jointwork",
        lambda v: 1 / (1 / v[0] - 1 / v[1]),
        "Две трубы вместе наполняют бассейн за {0} ч. Одна первая труба наполняет его за {1} ч. "
        "За сколько часов наполнит бассейн одна вторая труба?",
        "Екі құбыр бірге бассейнді {0} сағатта толтырады. Бірінші құбыр жалғыз өзі оны "
        "{1} сағатта толтырады. Екінші құбыр жалғыз өзі бассейнді неше сағатта толтырады?",
        "fraction",
    ),
    "diggers-three": Template(
        "jointwork",
        lambda v: _together(v[:3]),
        "Три экскаватора могут вырыть котлован, работая по отдельности: первый — за {0} дней, "
        "второй — за {1}, третий — за {2}. За сколько дней они выроют котлован вместе?",
        "Үш экскаватор шұңқырды жеке-жеке қаза алады: біріншісі — {0} күнде, екіншісі — "
        "{1} күнде, үшіншісі — {2} күнде. Бірге жұмыс істесе, шұңқырды неше күнде қазады?",
        "fraction",
    ),
    # ---- a fraction of a number and a number by its fraction (§ 29) ----
    "library-part": Template(
        "fractionof",
        lambda v: v[0] * v[1],
        "В школьной библиотеке {0} книг, {1} из них — сказки. Сколько сказок в библиотеке?",
        "Мектеп кітапханасында {0} кітап бар, оның {1} бөлігі — ертегілер. "
        "Кітапханада неше ертегі бар?",
        "whole",
    ),
    "trip-left": Template(
        "fractionof",
        lambda v: v[0] * (1 - v[1]),
        "Семья Аруны едет в Бурабай, весь путь — {0} км. Они уже проехали {1} пути. "
        "Сколько километров им осталось проехать?",
        "Аруна отбасы Бурабайға бара жатыр, бүкіл жол — {0} км. Олар жолдың {1} бөлігін "
        "жүріп өтті. Тағы неше километр жүру керек?",
        "whole",
    ),
    "book-whole": Template(
        "fractionof",
        lambda v: v[0] / v[1],
        "Алдияр прочитал {0} страниц, это {1} всей книги. Сколько страниц в книге?",
        "Алдияр {0} бет оқыды, бұл бүкіл кітаптың {1} бөлігі. Кітапта неше бет бар?",
        "whole",
    ),
    "robot-mass": Template(
        "fractionof",
        lambda v: v[0] / v[1],
        "Масса Пифика — {0} кг, это {1} массы робота Шестерёнки. "
        "Какова масса Шестерёнки в килограммах?",
        "Пификтің массасы — {0} кг, бұл Тетік роботтың массасының {1} бөлігі. "
        "Тетіктің массасы неше килограмм?",
        "whole",
    ),
    "park-rest": Template(
        "fractionof",
        lambda v: v[0] * (1 - v[1]) * (1 - v[2]),
        "В парке {0} деревьев. {1} из них — берёзы, {2} оставшихся деревьев — клёны, "
        "остальные — дубы. Сколько дубов в парке?",
        "Саябақта {0} ағаш бар. Оның {1} бөлігі — қайыңдар, қалған ағаштардың {2} бөлігі — "
        "үйеңкілер, қалғандары — емендер. Саябақта неше емен бар?",
        "whole",
    ),
    "hay-dry": Template(
        "fractionof",
        lambda v: v[0] / (1 - v[1]),
        "Трава при сушке теряет {1} своей массы. Сколько килограммов травы нужно скосить, "
        "чтобы получить {0} кг сена?",
        "Шөп кепкенде массасының {1} бөлігін жоғалтады. {0} кг пішен алу үшін неше килограмм "
        "шөп шабу керек?",
        "whole",
    ),
    # ---- adding and subtracting fractions in a story (§ 21–25) ----
    "reading-two-days": Template(
        "fractionstory",
        lambda v: v[0] + v[1],
        "Аруна в первый день прочитала {0} книги, во второй — {1} книги. "
        "Какую часть книги она прочитала за два дня?",
        "Аруна бірінші күні кітаптың {0} бөлігін, екінші күні {1} бөлігін оқыды. "
        "Екі күнде кітаптың қандай бөлігін оқыды?",
        "fraction",
    ),
    "road-left": Template(
        "fractionstory",
        lambda v: 1 - v[0] - v[1],
        "В первый день заасфальтировали {0} новой дороги, во второй — {1} дороги. "
        "Какую часть дороги осталось заасфальтировать?",
        "Бірінші күні жаңа жолдың {0} бөлігі, екінші күні {1} бөлігі асфальтталды. "
        "Жолдың қандай бөлігін асфальттау қалды?",
        "fraction",
    ),
    "homework-less": Template(
        "fractionstory",
        lambda v: v[0] + (v[0] - v[1]),
        "За первый час Алдияр сделал {0} домашнего задания, а за второй — на {1} меньше. "
        "Какую часть задания он сделал за два часа?",
        "Бірінші сағатта Алдияр үй тапсырмасының {0} бөлігін орындады, ал екінші сағатта — "
        "одан {1} бөлікке аз. Екі сағатта тапсырманың қандай бөлігін орындады?",
        "fraction",
    ),
    "boat-against": Template(
        "fractionstory",
        lambda v: v[0] - v[1],
        "Собственная скорость катера — {0} км/ч, скорость течения реки Иртыш — {1} км/ч. "
        "Найди скорость катера против течения (в км/ч).",
        "Катердің меншікті жылдамдығы — {0} км/сағ, Ертіс өзені ағысының жылдамдығы — "
        "{1} км/сағ. Катердің ағысқа қарсы жылдамдығын тап (км/сағ).",
        "fraction",
    ),
    "boat-with": Template(
        "fractionstory",
        lambda v: v[0] + v[1],
        "Собственная скорость лодки — {0} км/ч, скорость течения реки Или — {1} км/ч. "
        "Найди скорость лодки по течению (в км/ч).",
        "Қайықтың меншікті жылдамдығы — {0} км/сағ, Іле өзені ағысының жылдамдығы — "
        "{1} км/сағ. Қайықтың ағыспен жылдамдығын тап (км/сағ).",
        "fraction",
    ),
    "luggage-total": Template(
        "fractionstory",
        lambda v: v[0] + v[1] + v[2],
        "Дана летит в Астану. Её чемодан весит {0} кг, рюкзак — {1} кг, а сумка — {2} кг. "
        "Сколько килограммов весит весь багаж?",
        "Дана Астанаға ұшады. Оның чемоданы {0} кг, рюкзагы {1} кг, ал сөмкесі {2} кг. "
        "Бүкіл жүк неше килограмм?",
        "fraction",
    ),
    "rope-left": Template(
        "fractionstory",
        lambda v: v[0] - v[1] - v[2],
        "От верёвки длиной {0} м Тимур отрезал {1} м, а потом ещё {2} м. "
        "Сколько метров верёвки осталось?",
        "Тимур ұзындығы {0} м арқаннан {1} м, сосын тағы {2} м кесіп алды. "
        "Арқанның неше метрі қалды?",
        "fraction",
    ),
    # ---- decimals in a story (§ 35–42) ----
    "apples-price": Template(
        "decimalstory",
        lambda v: v[0] * v[1],
        "На ярмарке 1 кг апорта стоит {0} тг. Сколько тенге стоят {1} кг?",
        "Жәрмеңкеде 1 кг апорт {0} теңге тұрады. {1} кг апорт неше теңге тұрады?",
        "decimal",
    ),
    "bike-path": Template(
        "decimalstory",
        lambda v: v[0] * v[1],
        "Тимур едет на велосипеде со скоростью {0} км/ч. Сколько километров он проедет за {1} ч?",
        "Тимур велосипедпен {0} км/сағ жылдамдықпен келеді. {1} сағатта неше километр жүреді?",
        "decimal",
    ),
    "plot-area": Template(
        "decimalstory",
        lambda v: v[0] * v[1],
        "Длина огорода — {0} м, ширина — {1} м. Найди площадь огорода в квадратных метрах.",
        "Бақшаның ұзындығы — {0} м, ені — {1} м. Бақшаның ауданын шаршы метрмен тап.",
        "decimal",
    ),
    "cyclists-meet": Template(
        "decimalstory",
        lambda v: (v[0] + v[1]) * v[2],
        "Из двух сёл одновременно навстречу друг другу выехали два велосипедиста: один — "
        "со скоростью {0} км/ч, другой — {1} км/ч. Они встретились через {2} ч. "
        "Какова длина дороги между сёлами в километрах?",
        "Екі ауылдан бір мезгілде бір-біріне қарсы екі велосипедші шықты: біреуі — {0} км/сағ, "
        "екіншісі — {1} км/сағ жылдамдықпен. Олар {2} сағаттан кейін кездесті. "
        "Ауылдар арасындағы жол неше километр?",
        "decimal",
    ),
    "sweets-total": Template(
        "decimalstory",
        lambda v: v[0] * v[1] + v[2] * v[3],
        "Купили {0} кг конфет по {1} тг за килограмм и {2} кг печенья по {3} тг. "
        "Сколько тенге заплатили за всю покупку?",
        "{0} кг кәмпит (1 кг — {1} теңге) және {2} кг печенье (1 кг — {3} теңге) сатып алды. "
        "Бүкіл сатып алуға неше теңге төледі?",
        "decimal",
    ),
    "race-left": Template(
        "decimalstory",
        lambda v: v[0] * (1 - v[1] - v[2]),
        "Длина велопробега — {0} км. В первый день проехали {1} всего пути, во второй — {2}. "
        "Сколько километров осталось проехать?",
        "Велошеру ұзындығы — {0} км. Бірінші күні бүкіл жолдың {1} бөлігі, екінші күні {2} "
        "бөлігі жүріп өтілді. Тағы неше километр жүру керек?",
        "decimal",
    ),
}

LEVELS: dict[str, dict[str, tuple[str, ...]]] = {
    "jointwork": {
        "basic": ("fence-part", "robots-time", "tractors-time"),
        "intermediate": ("robots-time", "buses-meet", "fence-part"),
        "advanced": ("pipes-second", "diggers-three"),
    },
    "fractionof": {
        "basic": ("library-part", "trip-left"),
        "intermediate": ("book-whole", "robot-mass", "trip-left"),
        "advanced": ("park-rest", "hay-dry"),
    },
    "fractionstory": {
        "basic": ("reading-two-days", "road-left"),
        "intermediate": ("homework-less", "boat-against", "boat-with"),
        "advanced": ("luggage-total", "rope-left"),
    },
    "decimalstory": {
        "basic": ("apples-price", "bike-path"),
        "intermediate": ("plot-area", "cyclists-meet"),
        "advanced": ("sweets-total", "race-left"),
    },
}

# Pairs (and triples) of times whose joint time is a whole number: level A keeps answers whole.
NICE_PAIRS = ((3, 6), (4, 12), (6, 12), (10, 15), (12, 24), (6, 3), (20, 30), (12, 6), (15, 10))
NICE_TRIPLES = ((10, 12, 15), (6, 10, 15), (4, 6, 12), (12, 15, 20), (8, 12, 24), (6, 12, 12))


MAX_DENOMINATOR = {"basic": 12, "intermediate": 24, "advanced": 36}
# Denominators that share a small common multiple, as in the textbook's mixed-number problems.
FRIENDLY = (
    (2, 3),
    (2, 4),
    (3, 4),
    (2, 5),
    (3, 6),
    (4, 6),
    (2, 6),
    (4, 8),
    (3, 9),
    (5, 10),
    (2, 10),
    (4, 12),
    (3, 12),
    (6, 9),
)
SMALL_TIMES = (
    (2, 3),
    (3, 4),
    (2, 5),
    (3, 6),
    (4, 6),
    (4, 8),
    (6, 8),
    (5, 10),
    (6, 9),
    (4, 12),
    (6, 12),
    (3, 5),
)


def _friendly_pair() -> tuple[Fraction, Fraction]:
    d1, d2 = secrets.choice(FRIENDLY)
    if secrets.randbelow(2):
        d1, d2 = d2, d1
    return Fraction(_pick(1, d1 - 1), d1), Fraction(_pick(1, d2 - 1), d2)


def _proper(den_low: int, den_high: int) -> Fraction:
    d = _pick(den_low, den_high)
    return Fraction(_pick(1, d - 1), d)


def _numbers(key: str, level: str) -> list[Fraction]:
    """Numbers for a template that give a sensible answer (whole where the level needs it)."""
    if key == "fence-part":
        a, b = secrets.choice(SMALL_TIMES)
        return [Fraction(a), Fraction(b)] if secrets.randbelow(2) else [Fraction(b), Fraction(a)]
    if key in ("robots-time", "tractors-time", "buses-meet"):
        if level == "basic":
            a, b = secrets.choice(NICE_PAIRS)
        else:
            a, b = secrets.choice(SMALL_TIMES + NICE_PAIRS)
        return [Fraction(a), Fraction(b)]
    if key == "pipes-second":
        a, b = secrets.choice(NICE_PAIRS + ((4, 6), (5, 20), (3, 5)))
        return [_together([Fraction(a), Fraction(b)]), Fraction(a)]
    if key == "diggers-three":
        return [Fraction(x) for x in secrets.choice(NICE_TRIPLES)]
    if key in ("library-part", "trip-left"):
        part = _proper(3, 9)
        whole = part.denominator * _pick(4, 40 if key == "library-part" else 60)
        return [Fraction(whole), part]
    if key in ("book-whole", "robot-mass"):
        part = _proper(3, 9)
        whole = part.denominator * _pick(3, 30 if key == "book-whole" else 12)
        return [whole * part, part]
    if key == "park-rest":
        p, q = _proper(3, 6), _proper(3, 5)
        whole = p.denominator * q.denominator * _pick(2, 8)
        return [Fraction(whole), p, q]
    if key == "hay-dry":
        p = _proper(3, 5)
        hay = (1 - p).numerator * _pick(5, 40)
        return [Fraction(hay), p]
    if key == "reading-two-days":
        d = _pick(5, 12)
        a, b = _pick(1, d - 2), 0
        b = _pick(1, d - a - 1) if d - a > 1 else 1
        return [Fraction(a, d), Fraction(b, d)]
    if key == "road-left":
        d = _pick(6, 15)
        a = _pick(1, d - 3)
        b = _pick(1, d - a - 1)
        return [Fraction(a, d), Fraction(b, d)]
    if key == "homework-less":
        d = secrets.choice((4, 5, 6, 8, 9, 10))
        a = Fraction(_pick(2, d - 1), d)
        b = Fraction(1, secrets.choice((d, 2 * d) if d <= 6 else (d,)))
        return [a, min(b, a / 2)]
    if key in ("boat-against", "boat-with"):
        f1, f2 = _friendly_pair()
        return [_pick(12, 30) + f1, _pick(1, 3) + f2]
    if key == "luggage-total":
        f1, f2 = _friendly_pair()
        f3 = Fraction(_pick(1, f2.denominator - 1), f2.denominator)
        return [_pick(9, 14) + f1, _pick(3, 7) + f2, _pick(1, 4) + f3]
    if key == "rope-left":
        f1, f2 = _friendly_pair()
        f3 = Fraction(_pick(1, f1.denominator - 1), f1.denominator)
        return [_pick(14, 25) + f1, _pick(3, 6) + f2, _pick(2, 5) + f3]
    if key == "apples-price":
        return [Fraction(_pick(30, 90) * 10), Fraction(_pick(11, 89), 10)]
    if key == "bike-path":
        return [
            Fraction(_pick(101, 189), 10),
            Fraction(_pick(2, 5)) + Fraction(secrets.choice((0, 5)), 10),
        ]
    if key == "plot-area":
        return [Fraction(_pick(51, 199), 10), Fraction(_pick(21, 99), 10)]
    if key == "cyclists-meet":
        return [
            Fraction(_pick(121, 189), 10),
            Fraction(_pick(121, 199), 10),
            Fraction(secrets.choice((1, 2, 3)) * 10 + 5, 10),
        ]
    if key == "sweets-total":
        return [
            Fraction(_pick(5, 35), 10),
            Fraction(_pick(40, 90) * 10),
            Fraction(_pick(5, 35), 10),
            Fraction(_pick(40, 90) * 10),
        ]
    if key == "race-left":
        a, b = Fraction(_pick(2, 5), 10), Fraction(_pick(1, 3), 10)
        return [Fraction(_pick(20, 60) * 5), a, b]
    raise ValueError(key)


@dataclass(frozen=True)
class StoryProblem:
    kind: str  # template key
    values: tuple[str, ...]
    type: str = "story"

    @property
    def template(self) -> Template:
        return TEMPLATES[self.kind]

    @property
    def expected(self) -> Fraction:
        return self.template.answer([value(x) for x in self.values])

    def prompt(self, lang: Language) -> str:
        text = getattr(self.template, lang).format(*(show(x) for x in self.values))
        return f"{text} {HINT[self.template.hint][lang]}"

    def stored(self) -> dict:
        return {"type": "story", "kind": self.kind, "values": list(self.values)}


def make_story(topic: str, difficulty: str = "basic") -> StoryProblem:
    level = difficulty if difficulty in ("basic", "intermediate", "advanced") else "basic"
    for _ in range(300):
        key = secrets.choice(LEVELS[topic][level])
        numbers = _numbers(key, level)
        decimal = TEMPLATES[key].topic == "decimalstory"
        stored = tuple(
            dec_text(n)
            if decimal and n.denominator in (1, 2, 4, 5, 10, 20, 25, 50, 100)
            else frac_text(n)
            for n in numbers
        )
        problem = StoryProblem(key, stored)
        answer = problem.expected
        # Sensible answers only: positive, and whole where the topic asks for a whole number.
        if answer <= 0:
            continue
        if TEMPLATES[key].hint == "whole" and answer.denominator != 1:
            continue
        if TEMPLATES[key].hint == "decimal" and 10**6 % answer.denominator:
            continue
        # Fractions a grade 5 student can handle: smaller denominators at easier levels.
        if TEMPLATES[key].hint == "fraction" and answer.denominator > MAX_DENOMINATOR[level]:
            continue
        return problem
    raise RuntimeError(f"no sensible problem for {topic}")


def story_from_stored(data: dict) -> StoryProblem:
    return StoryProblem(data["kind"], tuple(data["values"]))
