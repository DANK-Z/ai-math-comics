"""Drills teach after a mistake: a hint, then the worked solution; levels adapt; mistakes return."""

from datetime import timedelta

from test_accounts import auth, student
from test_accounts import env as env

from app import practice
from app.stories import StoryProblem

ROBOTS = StoryProblem("robots-time", ("4", "6"))  # together: 12/5 = 2 2/5 h


def start(client, kid, topic="jointwork"):
    return client.post("/api/me/practice", json={"topic": topic, "lang": "ru"}, headers=auth(kid))


def answer(client, kid, task_id, value):
    return client.post(
        "/api/me/practice/answer",
        json={"taskId": task_id, "answer": value, "lang": "ru"},
        headers=auth(kid),
    ).json()


def test_hint_then_solution_then_next(env, monkeypatch):
    _, client = env
    monkeypatch.setattr(practice, "make_problem", lambda *a, **k: ROBOTS)
    kid = student(client, "aruna", "Аруна")
    task = start(client, kid).json()
    assert (task["level"], task["number"]) == ("A", 1)

    first = answer(client, kid, task["id"], "3")
    assert first["status"] == "incorrect" and not first["revealed"]
    assert first["steps"] and not any("2 2/5" in s for s in first["steps"])  # no answer yet
    assert first["next"]["id"] == task["id"]  # the same problem again

    second = answer(client, kid, task["id"], "5")
    assert second["revealed"] and "2 2/5" in second["steps"][-1]
    assert (
        second["next"]["number"] == 2 and second["next"]["level"] == "A"
    )  # stays at A after a reveal
    assert (
        client.post(
            "/api/me/practice/answer",
            json={"taskId": task["id"], "answer": "12/5", "lang": "ru"},
            headers=auth(kid),
        ).status_code
        == 409
    )


def test_levels_climb_after_clean_answers(env, monkeypatch):
    _, client = env
    monkeypatch.setattr(practice, "make_problem", lambda *a, **k: ROBOTS)
    kid = student(client, "dana", "Дана")
    task = start(client, kid).json()
    levels = [task["level"]]
    for _ in range(3):
        task = answer(client, kid, task["id"], "2 2/5")["next"]
        levels.append(task["level"])
    assert levels == ["A", "B", "C", "C"]
    # Non-stepped topics have no levels.
    assert start(client, kid, "gcd").json()["level"] is None


def test_mistakes_come_back_after_1_3_7_days(env, monkeypatch):
    _, client = env
    monkeypatch.setattr(practice, "make_problem", lambda *a, **k: ROBOTS)
    kid = student(client, "timur", "Тимур")
    task = start(client, kid).json()
    answer(client, kid, task["id"], "3")
    answer(client, kid, task["id"], "2 2/5")  # solved after one mistake → review tomorrow
    assert client.get("/api/me/repeat", headers=auth(kid)).json() == {"due": 0, "upcoming": 1}
    assert client.post("/api/me/repeat", json={"lang": "ru"}, headers=auth(kid)).status_code == 404

    day = practice.today()
    for offset, left in ((1, 1), (4, 1), (11, 0)):
        monkeypatch.setattr(practice, "today", lambda d=day + timedelta(days=offset): d)
        assert client.get("/api/me/repeat", headers=auth(kid)).json()["due"] == 1
        review = client.post("/api/me/repeat", json={"lang": "ru"}, headers=auth(kid)).json()
        assert review["review"] and review["total"] == 1
        assert answer(client, kid, review["id"], "2 2/5")["status"] == "correct"
        status = client.get("/api/me/repeat", headers=auth(kid)).json()
        assert status["due"] + status["upcoming"] == left


def test_mastery_for_the_student_and_the_class(env, monkeypatch):
    from test_accounts import make_class, teacher

    _, client = env
    monkeypatch.setattr(practice, "make_problem", lambda *a, **k: ROBOTS)
    token = teacher(client)
    school_class = make_class(client, token)
    kid = student(client, "aruna", "Аруна", school_class["code"])
    task = start(client, kid).json()
    for _ in range(3):  # A, B, C clean
        task = answer(client, kid, task["id"], "2 2/5")["next"]
    mine = client.get("/api/me/mastery", headers=auth(kid)).json()
    assert mine == [{"topic": "jointwork", "level": "B", "clean": 3, "tried": 4}]
    for _ in range(2):  # the fourth at C, then a fifth: two clean at C
        result = answer(client, kid, task["id"], "2 2/5")
        task = result["next"] or task
    mastery = client.get(
        f"/api/teacher/classes/{school_class['id']}/mastery", headers=auth(token)
    ).json()
    assert mastery["topics"] == ["jointwork"]
    assert mastery["students"][0]["topics"] == {"jointwork": "C"}


def test_consent_is_recorded_by_who_gave_it(env):
    import asyncio

    from sqlalchemy import select
    from test_accounts import make_class, teacher
    from test_family import parent

    from app.db import Database, User, default_database_url

    settings, client = env
    token = teacher(client)
    school_class = make_class(client, token)
    student(client, "aruna", "Аруна", school_class["code"])
    dana = student(client, "dana", "Дана")
    code = client.get("/api/me/family-code", headers=auth(dana)).json()["code"]
    mama = parent(client)
    added = client.post("/api/parent/children", json={"code": code}, headers=auth(mama))
    assert added.status_code == 201

    async def read():
        database = Database(settings.database_url or default_database_url(settings.data_dir))
        try:
            async with database.sessions() as session:
                users = (await session.scalars(select(User))).all()
                return {u.login or u.email: (u.consent_by, u.consent_version) for u in users}
        finally:
            await database.dispose()

    found = asyncio.run(read())
    assert found["aruna"] == ("self", "2026-12")
    assert found["dana"] == ("parent", "2026-12")
    assert found["aigul@school.kz"][0] == found["mama@family.kz"][0] == "self"


def test_hint_stats_and_the_parent_view(env, monkeypatch):
    from test_accounts import make_class, teacher
    from test_family import parent

    _, client = env
    monkeypatch.setattr(practice, "make_problem", lambda *a, **k: ROBOTS)
    token = teacher(client)
    school_class = make_class(client, token)
    kid = student(client, "aruna", "Аруна", school_class["code"])
    task = start(client, kid).json()
    answer(client, kid, task["id"], "3")  # hint...
    task = answer(client, kid, task["id"], "2 2/5")["next"]  # ...then solved
    answer(client, kid, task["id"], "3")
    task = answer(client, kid, task["id"], "4")["next"]  # needed the solution
    answer(client, kid, task["id"], "2 2/5")  # clean
    answer(client, kid, start(client, kid).json()["id"], "1")  # a hint, still open: not counted

    mastery = client.get(
        f"/api/teacher/classes/{school_class['id']}/mastery", headers=auth(token)
    ).json()
    assert mastery["hints"] == {"given": 2, "solvedAfter": 1, "revealed": 1}
    assert mastery["hintsByTopic"] == [
        {"topic": "jointwork", "given": 2, "solvedAfter": 1, "revealed": 1}
    ]

    code = client.get("/api/me/family-code", headers=auth(kid)).json()["code"]
    mama = parent(client)
    child = client.post("/api/parent/children", json={"code": code}, headers=auth(mama)).json()
    seen = client.get(f"/api/parent/children/{child['id']}/mastery", headers=auth(mama)).json()
    assert seen["topics"][0]["topic"] == "jointwork" and seen["topics"][0]["tried"] == 5
    assert seen["repeat"] == {"due": 0, "upcoming": 2}
    stranger = parent(client, "other@family.kz")
    assert (
        client.get(
            f"/api/parent/children/{child['id']}/mastery", headers=auth(stranger)
        ).status_code
        == 404
    )
