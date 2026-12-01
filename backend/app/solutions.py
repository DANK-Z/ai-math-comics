# ruff: noqa: E501
"""Worked solutions of drill problems, step by step, in Russian and Kazakh.

``steps(problem, lang)`` returns short lines; the last one carries the answer. After the first
wrong answer a drill shows the steps without the last (the way to the answer); after the
second it shows them all and moves on. Every number comes from the problem itself.
"""

import math
from fractions import Fraction

from .problems import EquationProblem, Problem
from .schemas import Language


def fr(v: Fraction) -> str:
    """7/12, 2 1/3, 5 or −3/4."""
    sign = "−" if v < 0 else ""
    v = abs(v)
    if v.denominator == 1:
        return f"{sign}{v.numerator}"
    whole, rest = divmod(v.numerator, v.denominator)
    return f"{sign}{whole} {rest}/{v.denominator}" if whole else f"{sign}{rest}/{v.denominator}"


def improper(v: Fraction) -> str:
    return f"{v.numerator}/{v.denominator}" if v.denominator != 1 else str(v.numerator)


def dec(v: Fraction) -> str:
    """4,25 or −7 — a finite decimal with a comma (a fraction when it is not finite)."""
    if 10**6 % v.denominator:
        return fr(v)
    sign = "−" if v < 0 else ""
    v = abs(v)
    whole = v.numerator // v.denominator
    rest, digits = v - whole, ""
    while rest:
        rest *= 10
        digit = rest.numerator // rest.denominator
        digits += str(digit)
        rest -= digit
    return f"{sign}{whole},{digits}" if digits else f"{sign}{whole}"


def num(v: Fraction) -> str:
    """A number as the topic writes it: decimals with a comma, otherwise fractions."""
    return (
        dec(v)
        if 10**6 % v.denominator == 0 and v.denominator in (1, 2, 4, 5, 10, 20, 25, 50, 100, 1000)
        else fr(v)
    )


def paren(v: Fraction) -> str:
    return f"({num(v)})" if v < 0 else num(v)


def plural(n: Fraction | int, one: str, few: str, many: str) -> str:
    """Russian word form for a count: 1 день, 2 дня, 5 дней (fractions take «few»)."""
    if isinstance(n, Fraction) and n.denominator != 1:
        return few
    n = abs(int(n))
    if n % 10 == 1 and n % 100 != 11:
        return one
    return few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many


def t(lang: Language, ru: str, kk: str) -> str:
    return ru if lang == "ru" else kk


def _factors(n: int) -> list[int]:
    out, p = [], 2
    while p * p <= n:
        while n % p == 0:
            out.append(p)
            n //= p
        p += 1
    if n > 1:
        out.append(n)
    return out


def _sum_steps(a: Fraction, b: Fraction, sign: str, lang: Language) -> list[str]:
    """a ± b for common fractions and mixed numbers, through a common denominator."""
    out = []
    if a.denominator != 1 and a > 1 or b.denominator != 1 and b > 1:
        out.append(
            t(
                lang,
                f"Переведём в неправильные дроби: {fr(a)} = {improper(a)}, {fr(b)} = {improper(b)}.",
                f"Бұрыс бөлшекке айналдырамыз: {fr(a)} = {improper(a)}, {fr(b)} = {improper(b)}.",
            )
        )
    lcd = math.lcm(a.denominator, b.denominator)
    na, nb = a.numerator * (lcd // a.denominator), b.numerator * (lcd // b.denominator)
    if a.denominator != b.denominator:
        moved = ", ".join(
            f"{improper(x)} = {n}/{lcd}" for x, n in ((a, na), (b, nb)) if x.denominator != lcd
        )
        out.append(
            t(
                lang,
                f"Общий знаменатель {lcd}: {moved}.",
                f"Ортақ бөлім {lcd}: {moved}.",
            )
        )
    raw = na + nb if sign == "+" else na - nb
    result = Fraction(raw, lcd)
    line = f"{na}/{lcd} {sign} {nb}/{lcd} = {raw}/{lcd}"
    if result.denominator != lcd or abs(result) >= 1 or raw == 0:
        line += f" = {fr(result)}"
    out.append(line + ".")
    return out


# ---- per problem type ----------------------------------------------------------------------


def _fraction_share(p: Problem, lang: Language) -> list[str]:
    total = sum((Fraction(x) for x in p.portions), Fraction())
    out = []
    if len(p.portions) > 1:
        out.append(
            t(
                lang,
                f"Сложим всё количество: {' + '.join(p.portions)} = {fr(total)}.",
                f"Барлық мөлшерді қосамыз: {' + '.join(p.portions)} = {fr(total)}.",
            )
        )
    else:
        out.append(t(lang, f"Всего делим: {fr(total)}.", f"Барлығы бөлінеді: {fr(total)}."))
    out.append(
        t(
            lang,
            f"Делим поровну на {p.friends}: {fr(total)} : {p.friends} = {fr(p.expected)}.",
            f"{p.friends} досқа тең бөлеміз: {fr(total)} : {p.friends} = {fr(p.expected)}.",
        )
    )
    return out


def _equation(p: EquationProblem, lang: Language) -> list[str]:
    a, b, c, x = p.a, p.b, p.c, int(p.expected)
    if p.kind == "add":
        return [
            t(
                lang,
                "x — неизвестное слагаемое: из суммы вычтем известное.",
                "x — белгісіз қосылғыш: қосындыдан белгілі қосылғышты азайтамыз.",
            ),
            f"x = {b} − {a} = {x}.",
        ]
    if p.kind == "sub":
        return [
            t(
                lang,
                "x — неизвестное уменьшаемое: к разности прибавим вычитаемое.",
                "x — белгісіз азайғыш: айырмаға азайтқышты қосамыз.",
            ),
            f"x = {b} + {a} = {x}.",
        ]
    if p.kind == "mul":
        return [
            t(
                lang,
                "x — неизвестный множитель: произведение разделим на известный множитель.",
                "x — белгісіз көбейткіш: көбейтіндіні белгілі көбейткішке бөлеміз.",
            ),
            f"x = {b} : {a} = {x}.",
        ]
    if p.kind == "div":
        return [
            t(
                lang,
                "x — неизвестное делимое: частное умножим на делитель.",
                "x — белгісіз бөлінгіш: бөліндіні бөлгішке көбейтеміз.",
            ),
            f"x = {b} · {a} = {x}.",
        ]
    if p.kind == "mul_add":
        return [f"{a} · x = {c} − {b} = {c - b}.", f"x = {c - b} : {a} = {x}."]
    return [f"{a} · x = {c} + {b} = {c + b}.", f"x = {c + b} : {a} = {x}."]


def _gcd(p, lang: Language) -> list[str]:
    fa, fb = "·".join(map(str, _factors(p.a))), "·".join(map(str, _factors(p.b)))
    g = math.gcd(p.a, p.b)
    first = t(
        lang,
        f"Разложим на простые множители: {p.a} = {fa}, {p.b} = {fb}.",
        f"Жай көбейткіштерге жіктейміз: {p.a} = {fa}, {p.b} = {fb}.",
    )
    if p.kind == "gcd":
        return [
            first,
            t(
                lang,
                f"Перемножим общие множители: НОД({p.a}; {p.b}) = {g}.",
                f"Ортақ көбейткіштерді көбейтеміз: ЕҮОБ({p.a}; {p.b}) = {g}.",
            ),
        ]
    return [
        first,
        t(lang, f"НОД({p.a}; {p.b}) = {g}.", f"ЕҮОБ({p.a}; {p.b}) = {g}."),
        t(
            lang,
            f"НОК = {p.a} · {p.b} : {g} = {math.lcm(p.a, p.b)}.",
            f"ЕКОЕ = {p.a} · {p.b} : {g} = {math.lcm(p.a, p.b)}.",
        ),
    ]


def _decimals(p, lang: Language) -> list[str]:
    a = Fraction(p.a, 10)
    if p.kind == "mul":
        return [
            t(
                lang,
                f"Умножим как целые: {p.a} · {p.b} = {p.a * p.b}.",
                f"Бүтін сандар сияқты көбейтеміз: {p.a} · {p.b} = {p.a * p.b}.",
            ),
            t(
                lang,
                f"Отделим запятой одну цифру: {dec(p.expected)}.",
                f"Үтірмен бір цифрды бөлеміз: {dec(p.expected)}.",
            ),
        ]
    b = Fraction(p.b, 10)
    sign = "+" if p.kind == "add" else "−"
    raw = p.a + p.b if p.kind == "add" else p.a - p.b
    return [
        t(
            lang,
            f"Запишем в десятых: {dec(a)} = {p.a} десятых, {dec(b)} = {p.b} десятых.",
            f"Ондықпен жазамыз: {dec(a)} = {p.a} ондық, {dec(b)} = {p.b} ондық.",
        ),
        t(
            lang,
            f"{p.a} {sign} {p.b} = {raw} десятых = {dec(p.expected)}.",
            f"{p.a} {sign} {p.b} = {raw} ондық = {dec(p.expected)}.",
        ),
    ]


def _parts(p, lang: Language) -> list[str]:
    parts = p.left + p.right
    one = Fraction(p.total, parts)
    k = max(p.left, p.right) if p.ask_bigger else min(p.left, p.right)
    return [
        t(
            lang,
            f"Всего частей: {p.left} + {p.right} = {parts}.",
            f"Барлық бөлік: {p.left} + {p.right} = {parts}.",
        ),
        t(
            lang,
            f"Одна часть: {p.total} : {parts} = {num(one)} см.",
            f"Бір бөлік: {p.total} : {parts} = {num(one)} см.",
        ),
        t(
            lang,
            f"Нужная часть — {k} {plural(k, 'часть', 'части', 'частей')}: {num(one)} · {k} = {num(p.expected)} см.",
            f"Керек бөлік — {k} бөлік: {num(one)} · {k} = {num(p.expected)} см.",
        ),
    ]


def _fraction_sum(p, lang: Language) -> list[str]:
    a, b = p._value(p.a), p._value(p.b)
    return _sum_steps(a, b, "+" if p.kind == "add" else "−", lang)


def _signed(p, lang: Language) -> list[str]:
    a, b, c = Fraction(p.a), Fraction(p.b), Fraction(p.c)
    if p.kind == "mix":
        bc = b * c
        return [
            t(
                lang,
                f"Сначала умножение: {paren(b)} · {paren(c)} = {num(bc)}.",
                f"Алдымен көбейту: {paren(b)} · {paren(c)} = {num(bc)}.",
            ),
            t(
                lang,
                f"Потом сложение: {num(a)} + {paren(bc)} = {num(p.expected)}.",
                f"Сосын қосу: {num(a)} + {paren(bc)} = {num(p.expected)}.",
            ),
        ]
    if p.kind in ("mul", "div"):
        same = (a < 0) == (b < 0)
        op = "·" if p.kind == "mul" else ":"
        return [
            t(
                lang,
                "Одинаковые знаки — плюс, разные — минус."
                if same
                else "Разные знаки — ответ с минусом.",
                "Таңбалары бірдей — плюс, әртүрлі — минус."
                if same
                else "Таңбалары әртүрлі — жауап минуспен.",
            ),
            f"{num(abs(a))} {op} {num(abs(b))} = {num(abs(p.expected))}"
            + (f" → {num(p.expected)}." if p.expected < 0 else "."),
        ]
    second = b if p.kind == "add" else -b
    out = []
    if p.kind == "sub":
        out.append(
            t(
                lang,
                f"Вычитание заменим сложением с противоположным: {num(a)} − {paren(b)} = {num(a)} + {paren(second)}.",
                f"Азайтуды қарама-қарсы санды қосумен алмастырамыз: {num(a)} − {paren(b)} = {num(a)} + {paren(second)}.",
            )
        )
    if (a < 0) == (second < 0):
        out.append(
            t(
                lang,
                f"Знаки одинаковые: сложим модули {num(abs(a))} + {num(abs(second))} и оставим знак.",
                f"Таңбалары бірдей: модульдерді қосамыз {num(abs(a))} + {num(abs(second))}, таңбасы сақталады.",
            )
        )
    else:
        out.append(
            t(
                lang,
                "Знаки разные: из большего модуля вычтем меньший и возьмём знак числа с большим модулем.",
                "Таңбалары әртүрлі: үлкен модульден кішісін азайтып, модулі үлкен санның таңбасын аламыз.",
            )
        )
    out.append(f"{num(a)} + {paren(second)} = {num(p.expected)}.")
    return out


def _linear(p, lang: Language) -> list[str]:
    x = p.expected
    if p.brackets:
        ab = p.a * p.b
        return [
            t(
                lang,
                f"Раскроем скобки: {p.a}x {'+' if ab > 0 else '−'} {abs(ab)} = {num(Fraction(p.d))}.",
                f"Жақшаны ашамыз: {p.a}x {'+' if ab > 0 else '−'} {abs(ab)} = {num(Fraction(p.d))}.",
            ),
            f"{p.a}x = {num(Fraction(p.d))} {'−' if ab > 0 else '+'} {abs(ab)} = {num(Fraction(p.d - ab))}.",
            f"x = {num(Fraction(p.d - ab))} : {p.a} = {num(x)}.",
        ]
    if p.c == 0:
        return [
            t(
                lang,
                f"Перенесём {abs(p.b)} в правую часть с противоположным знаком.",
                f"{abs(p.b)} санын қарама-қарсы таңбамен оң жаққа шығарамыз.",
            ),
            f"{p.a}x = {num(Fraction(p.d))} {'−' if p.b > 0 else '+'} {abs(p.b)} = {num(Fraction(p.d - p.b))}.",
            f"x = {num(Fraction(p.d - p.b))} : {p.a} = {num(x)}.",
        ]
    return [
        t(
            lang,
            "Соберём x слева, числа справа (переносим с противоположным знаком).",
            "x-терді сол жаққа, сандарды оң жаққа жинаймыз (қарама-қарсы таңбамен).",
        ),
        f"{p.a}x − {p.c}x = {num(Fraction(p.d))} {'−' if p.b > 0 else '+'} {abs(p.b)}",
        f"{p.a - p.c}x = {num(Fraction(p.d - p.b))}",
        f"x = {num(Fraction(p.d - p.b))} : {paren(Fraction(p.a - p.c))} = {num(x)}.",
    ]


def _decimal_ops(p, lang: Language) -> list[str]:
    a, b = Fraction(p.a), Fraction(p.b)
    if p.kind == "round":
        place = 1 if p.b == "0.1" else 2
        digits = dec(a).partition(",")[2]
        nxt = int(digits[place]) if len(digits) > place else 0
        return [
            t(
                lang,
                f"Смотрим на цифру после {'десятых' if place == 1 else 'сотых'}: это {nxt}.",
                f"{'Ондықтан' if place == 1 else 'Жүздіктен'} кейінгі цифрға қараймыз: ол {nxt}.",
            ),
            t(
                lang,
                "5 или больше — увеличиваем на 1."
                if nxt >= 5
                else "Меньше 5 — оставляем как есть.",
                "5 немесе одан үлкен — 1-ге арттырамыз."
                if nxt >= 5
                else "5-тен кіші — өзгертпейміз.",
            ),
            t(lang, f"Ответ: {dec(p.expected)}.", f"Жауабы: {dec(p.expected)}."),
        ]
    if p.kind == "shift":
        zeros = {"10": 1, "100": 2, "1000": 3, "0.1": 1, "0.01": 2}[p.b]
        right = p.b in ("10", "100", "1000")
        return [
            t(
                lang,
                f"Умножить на {dec(b)} — перенести запятую {'вправо' if right else 'влево'} на {zeros} {'цифру' if zeros == 1 else 'цифры'}.",
                f"{dec(b)}-ге көбейту — үтірді {'оңға' if right else 'солға'} {zeros} цифрға жылжыту.",
            ),
            f"{dec(a)} · {dec(b)} = {dec(p.expected)}.",
        ]
    if p.kind == "mul":
        places = len(dec(a).partition(",")[2]) + len(dec(b).partition(",")[2])
        ia, ib = int(str(dec(a)).replace(",", "")), int(str(dec(b)).replace(",", ""))
        return [
            t(
                lang,
                f"Умножим как целые: {ia} · {ib} = {ia * ib}.",
                f"Бүтін сандар сияқты көбейтеміз: {ia} · {ib} = {ia * ib}.",
            ),
            t(
                lang,
                f"После запятой в множителях {places} {'цифра' if places == 1 else 'цифры'} — столько же отделим в ответе: {dec(p.expected)}.",
                f"Көбейткіштерде үтірден кейін {places} цифр — жауапта да сонша бөлеміз: {dec(p.expected)}.",
            ),
        ]
    if b.denominator == 1:
        return [
            t(
                lang,
                "Делим как целые; запятую в частном ставим, когда закончилась целая часть делимого.",
                "Бүтін сандар сияқты бөлеміз; бөлінгіштің бүтін бөлігі біткенде бөліндіге үтір қоямыз.",
            ),
            f"{dec(a)} : {dec(b)} = {dec(p.expected)}.",
        ]
    shift = len(dec(b).partition(",")[2])
    k = 10**shift
    return [
        t(
            lang,
            f"Перенесём запятую в делимом и делителе на {shift} {'цифру' if shift == 1 else 'цифры'} вправо: {dec(a)} : {dec(b)} = {dec(a * k)} : {dec(b * k)}.",
            f"Бөлінгіш пен бөлгіштегі үтірді оңға {shift} цифрға жылжытамыз: {dec(a)} : {dec(b)} = {dec(a * k)} : {dec(b * k)}.",
        ),
        f"{dec(a * k)} : {dec(b * k)} = {dec(p.expected)}.",
    ]


def _story(p, lang: Language) -> list[str]:  # noqa: C901 - one branch per story type
    from .stories import value

    v = [value(x) for x in p.values]
    k, ans = p.kind, p.expected
    if k == "fence-part":
        return [
            t(
                lang,
                f"За 1 ч Алдияр красит 1/{v[0]} забора, Аруна — 1/{v[1]}.",
                f"1 сағатта Алдияр қоршаудың 1/{v[0]} бөлігін, Аруна 1/{v[1]} бөлігін сырлайды.",
            ),
            *_sum_steps(1 / v[0], 1 / v[1], "+", lang),
        ]
    if k in ("robots-time", "tractors-time", "buses-meet"):
        rate = 1 / v[0] + 1 / v[1]
        return [
            t(
                lang,
                f"За 1 ч первый проходит 1/{v[0]} всей работы (пути), второй — 1/{v[1]}.",
                f"1 сағатта біріншісі бүкіл жұмыстың (жолдың) 1/{v[0]} бөлігін, екіншісі 1/{v[1]} бөлігін орындайды.",
            ),
            t(
                lang,
                f"Вместе за 1 ч: 1/{v[0]} + 1/{v[1]} = {fr(rate)}.",
                f"Бірге 1 сағатта: 1/{v[0]} + 1/{v[1]} = {fr(rate)}.",
            ),
            t(
                lang,
                f"Время: 1 : {fr(rate)} = {fr(ans)} ч.",
                f"Уақыт: 1 : {fr(rate)} = {fr(ans)} сағ.",
            ),
        ]
    if k == "pipes-second":
        both, first = 1 / v[0], 1 / v[1]
        return [
            t(
                lang,
                f"Вместе за 1 ч наполняется 1 : {fr(v[0])} = {fr(both)} бассейна, первая труба — 1/{v[1]}.",
                f"Бірге 1 сағатта бассейннің 1 : {fr(v[0])} = {fr(both)} бөлігі толады, бірінші құбыр — 1/{v[1]}.",
            ),
            t(
                lang,
                f"Вторая труба за 1 ч: {fr(both)} − 1/{v[1]} = {fr(both - first)}.",
                f"Екінші құбыр 1 сағатта: {fr(both)} − 1/{v[1]} = {fr(both - first)}.",
            ),
            t(
                lang,
                f"Время второй трубы: 1 : {fr(both - first)} = {fr(ans)} ч.",
                f"Екінші құбырдың уақыты: 1 : {fr(both - first)} = {fr(ans)} сағ.",
            ),
        ]
    if k == "diggers-three":
        rate = sum(1 / x for x in v)
        return [
            t(
                lang,
                f"За 1 день вместе: 1/{v[0]} + 1/{v[1]} + 1/{v[2]} = {fr(rate)} котлована.",
                f"Бірге 1 күнде: 1/{v[0]} + 1/{v[1]} + 1/{v[2]} = {fr(rate)} шұңқыр.",
            ),
            t(
                lang,
                f"Время: 1 : {fr(rate)} = {fr(ans)} {plural(ans, 'день', 'дня', 'дней')}.",
                f"Уақыт: 1 : {fr(rate)} = {fr(ans)} күн.",
            ),
        ]
    if k == "library-part":
        part = v[1]
        return [
            t(
                lang,
                f"Чтобы найти {fr(part)} от числа, делим на {part.denominator} и умножаем на {part.numerator}.",
                f"Саннан {fr(part)} бөлігін табу үшін {part.denominator}-ге бөліп, {part.numerator}-ге көбейтеміз.",
            ),
            f"{num(v[0])} : {part.denominator} · {part.numerator} = {num(ans)}.",
        ]
    if k == "trip-left":
        done = v[0] * v[1]
        return [
            t(
                lang,
                f"Проехали: {num(v[0])} : {v[1].denominator} · {v[1].numerator} = {num(done)} км.",
                f"Жүріп өтті: {num(v[0])} : {v[1].denominator} · {v[1].numerator} = {num(done)} км.",
            ),
            t(
                lang,
                f"Осталось: {num(v[0])} − {num(done)} = {num(ans)} км.",
                f"Қалды: {num(v[0])} − {num(done)} = {num(ans)} км.",
            ),
        ]
    if k in ("book-whole", "robot-mass"):
        part = v[1]
        return [
            t(
                lang,
                f"Число по его дроби {fr(part)}: делим на {part.numerator} и умножаем на {part.denominator}.",
                f"Бөлшегі {fr(part)} бойынша санды табу: {part.numerator}-ге бөліп, {part.denominator}-ге көбейтеміз.",
            ),
            f"{num(v[0])} : {part.numerator} · {part.denominator} = {num(ans)}.",
        ]
    if k == "park-rest":
        birch = v[0] * v[1]
        rest = v[0] - birch
        maple = rest * v[2]
        return [
            t(
                lang,
                f"Берёзы: {num(v[0])} : {v[1].denominator} · {v[1].numerator} = {num(birch)}; остальных: {num(v[0])} − {num(birch)} = {num(rest)}.",
                f"Қайыңдар: {num(v[0])} : {v[1].denominator} · {v[1].numerator} = {num(birch)}; қалғаны: {num(v[0])} − {num(birch)} = {num(rest)}.",
            ),
            t(
                lang,
                f"Клёны: {num(rest)} : {v[2].denominator} · {v[2].numerator} = {num(maple)}.",
                f"Үйеңкілер: {num(rest)} : {v[2].denominator} · {v[2].numerator} = {num(maple)}.",
            ),
            t(
                lang,
                f"Дубы: {num(rest)} − {num(maple)} = {num(ans)}.",
                f"Емендер: {num(rest)} − {num(maple)} = {num(ans)}.",
            ),
        ]
    if k == "hay-dry":
        left = 1 - v[1]
        return [
            t(
                lang,
                f"Сено — это 1 − {fr(v[1])} = {fr(left)} травы.",
                f"Пішен — шөптің 1 − {fr(v[1])} = {fr(left)} бөлігі.",
            ),
            t(
                lang,
                f"Трава: {num(v[0])} : {left.numerator} · {left.denominator} = {num(ans)} кг.",
                f"Шөп: {num(v[0])} : {left.numerator} · {left.denominator} = {num(ans)} кг.",
            ),
        ]
    if k in ("reading-two-days", "boat-with"):
        head = t(
            lang,
            "По течению скорости складываются." if k == "boat-with" else "Сложим части за два дня.",
            "Ағыспен жылдамдықтар қосылады."
            if k == "boat-with"
            else "Екі күндегі бөліктерді қосамыз.",
        )
        return [head, *_sum_steps(v[0], v[1], "+", lang)]
    if k == "boat-against":
        return [
            t(
                lang,
                "Против течения из собственной скорости вычитаем скорость течения.",
                "Ағысқа қарсы меншікті жылдамдықтан ағыс жылдамдығын азайтамыз.",
            ),
            *_sum_steps(v[0], v[1], "−", lang),
        ]
    if k == "road-left":
        done = v[0] + v[1]
        return [
            t(
                lang,
                f"Сделано за два дня: {fr(v[0])} + {fr(v[1])} = {fr(done)}.",
                f"Екі күнде істелді: {fr(v[0])} + {fr(v[1])} = {fr(done)}.",
            ),
            t(
                lang,
                f"Осталось: 1 − {fr(done)} = {fr(ans)}.",
                f"Қалды: 1 − {fr(done)} = {fr(ans)}.",
            ),
        ]
    if k == "homework-less":
        second = v[0] - v[1]
        return [
            t(
                lang,
                f"За второй час: {fr(v[0])} − {fr(v[1])} = {fr(second)}.",
                f"Екінші сағатта: {fr(v[0])} − {fr(v[1])} = {fr(second)}.",
            ),
            t(
                lang,
                f"За два часа: {fr(v[0])} + {fr(second)} = {fr(ans)}.",
                f"Екі сағатта: {fr(v[0])} + {fr(second)} = {fr(ans)}.",
            ),
        ]
    if k == "luggage-total":
        first = v[0] + v[1]
        return [
            t(
                lang,
                f"Чемодан и рюкзак: {fr(v[0])} + {fr(v[1])} = {fr(first)} кг.",
                f"Чемодан мен рюкзак: {fr(v[0])} + {fr(v[1])} = {fr(first)} кг.",
            ),
            t(
                lang,
                f"Вместе с сумкой: {fr(first)} + {fr(v[2])} = {fr(ans)} кг.",
                f"Сөмкемен бірге: {fr(first)} + {fr(v[2])} = {fr(ans)} кг.",
            ),
        ]
    if k == "rope-left":
        cut = v[1] + v[2]
        return [
            t(
                lang,
                f"Отрезали всего: {fr(v[1])} + {fr(v[2])} = {fr(cut)} м.",
                f"Барлығы кесілді: {fr(v[1])} + {fr(v[2])} = {fr(cut)} м.",
            ),
            t(
                lang,
                f"Осталось: {fr(v[0])} − {fr(cut)} = {fr(ans)} м.",
                f"Қалды: {fr(v[0])} − {fr(cut)} = {fr(ans)} м.",
            ),
        ]
    if k in ("apples-price", "bike-path", "plot-area"):
        what = {
            "apples-price": ("Цена × масса", "Баға × масса"),
            "bike-path": ("Путь = скорость × время", "Жол = жылдамдық × уақыт"),
            "plot-area": ("Площадь = длина × ширина", "Аудан = ұзындық × ені"),
        }[k]
        return [t(lang, f"{what[0]}.", f"{what[1]}."), f"{dec(v[0])} · {dec(v[1])} = {dec(ans)}."]
    if k == "cyclists-meet":
        speed = v[0] + v[1]
        return [
            t(
                lang,
                f"Скорость сближения: {dec(v[0])} + {dec(v[1])} = {dec(speed)} км/ч.",
                f"Жақындасу жылдамдығы: {dec(v[0])} + {dec(v[1])} = {dec(speed)} км/сағ.",
            ),
            t(
                lang,
                f"Дорога: {dec(speed)} · {dec(v[2])} = {dec(ans)} км.",
                f"Жол: {dec(speed)} · {dec(v[2])} = {dec(ans)} км.",
            ),
        ]
    if k == "sweets-total":
        x, y = v[0] * v[1], v[2] * v[3]
        return [
            t(
                lang,
                f"Конфеты: {dec(v[0])} · {dec(v[1])} = {dec(x)} тг, печенье: {dec(v[2])} · {dec(v[3])} = {dec(y)} тг.",
                f"Кәмпит: {dec(v[0])} · {dec(v[1])} = {dec(x)} теңге, печенье: {dec(v[2])} · {dec(v[3])} = {dec(y)} теңге.",
            ),
            t(
                lang,
                f"Всего: {dec(x)} + {dec(y)} = {dec(ans)} тг.",
                f"Барлығы: {dec(x)} + {dec(y)} = {dec(ans)} теңге.",
            ),
        ]
    if k == "race-left":
        done = v[1] + v[2]
        return [
            t(
                lang,
                f"Проехали: {dec(v[1])} + {dec(v[2])} = {dec(done)} пути, осталось 1 − {dec(done)} = {dec(1 - done)}.",
                f"Жүріп өтті: {dec(v[1])} + {dec(v[2])} = {dec(done)}, қалды 1 − {dec(done)} = {dec(1 - done)}.",
            ),
            t(
                lang,
                f"Осталось км: {dec(v[0])} · {dec(1 - done)} = {dec(ans)}.",
                f"Қалған км: {dec(v[0])} · {dec(1 - done)} = {dec(ans)}.",
            ),
        ]
    return [t(lang, f"Ответ: {num(ans)}.", f"Жауабы: {num(ans)}.")]


def steps(problem, lang: Language) -> list[str]:
    """Worked solution lines; the last line holds the answer."""
    from .practice import (
        DecimalOpsProblem,
        DecimalProblem,
        FractionSumProblem,
        GcdProblem,
        Generated,
        LinearProblem,
        PartsProblem,
        SignedProblem,
    )
    from .stories import StoryProblem

    if isinstance(problem, Generated):
        inner = problem.inner
        return (
            _equation(inner, lang)
            if isinstance(inner, EquationProblem)
            else _fraction_share(inner, lang)
        )
    handlers = (
        (GcdProblem, _gcd),
        (DecimalProblem, _decimals),
        (PartsProblem, _parts),
        (FractionSumProblem, _fraction_sum),
        (SignedProblem, _signed),
        (LinearProblem, _linear),
        (DecimalOpsProblem, _decimal_ops),
        (StoryProblem, _story),
    )
    for kind, handler in handlers:
        if isinstance(problem, kind):
            return handler(problem, lang)
    return [t(lang, f"Ответ: {num(problem.expected)}.", f"Жауабы: {num(problem.expected)}.")]


def hint(problem, lang: Language) -> list[str]:
    """The way to the answer without the answer itself (all steps but the last)."""
    lines = steps(problem, lang)
    return (
        lines[:-1]
        if len(lines) > 1
        else [
            t(
                lang,
                "Попробуй ещё раз: перечитай условие и проверь вычисления.",
                "Тағы көр: шартты қайта оқып, есептеуді тексер.",
            )
        ]
    )
