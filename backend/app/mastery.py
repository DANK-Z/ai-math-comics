"""Mastery by topic: the level (A, B, C) a student has shown in drills, for them and the class.

A level counts once the student solved two problems of it (or harder) without a mistake; the topics
without levels count at A. Drills, reviews and the daily task all count (every PracticeTask).
"""

from collections import defaultdict
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import select

from .auth import Session, current_student, current_teacher
from .classroom import own_class
from .db import PracticeTask, Role, User
from .practice import TOPICS
from .presence import short_name

router = APIRouter(prefix="/api")
Student = Annotated[User, Depends(current_student)]
Teacher = Annotated[User, Depends(current_teacher)]

Level = Literal["A", "B", "C"]
CLEAN_NEEDED = 2
ORDER = ("A", "B", "C")


class TopicMastery(BaseModel):
    topic: str
    level: Level | None  # best level shown (two clean solves), None if not yet
    clean: int  # problems solved with no mistake
    tried: int  # problems met


class PupilMastery(BaseModel):
    id: int
    name: str
    topics: dict[str, Level | Literal["tried"]]


class ClassMastery(BaseModel):
    topics: list[str]
    students: list[PupilMastery]


def _summarise(tasks: list[PracticeTask]) -> dict[str, TopicMastery]:
    clean: dict[tuple[str, str], int] = defaultdict(int)
    stats: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for task in tasks:
        if task.topic not in TOPICS:
            continue
        stats[task.topic][1] += 1
        if task.solved_at is not None and not task.misses and task.revealed_at is None:
            stats[task.topic][0] += 1
            clean[(task.topic, task.level or "A")] += 1
    out = {}
    for topic, (n_clean, tried) in stats.items():
        # A clean answer at a level also shows the levels below it.
        at_least = {lv: sum(clean[(topic, x)] for x in ORDER[i:]) for i, lv in enumerate(ORDER)}
        level = next((lv for lv in ("C", "B", "A") if at_least[lv] >= CLEAN_NEEDED), None)
        out[topic] = TopicMastery(topic=topic, level=level, clean=n_clean, tried=tried)
    return out


@router.get("/me/mastery", response_model=list[TopicMastery])
async def my_mastery(user: Student, session: Session, response: Response):
    response.headers["Cache-Control"] = "no-store"
    tasks = (
        await session.scalars(select(PracticeTask).where(PracticeTask.student_id == user.id))
    ).all()
    summary = _summarise(list(tasks))
    return [summary[t] for t in TOPICS if t in summary]


@router.get("/teacher/classes/{class_id}/mastery", response_model=ClassMastery)
async def class_mastery(class_id: int, user: Teacher, session: Session, response: Response):
    response.headers["Cache-Control"] = "no-store"
    await own_class(session, user, class_id)
    students = (
        await session.scalars(
            select(User)
            .where(User.class_id == class_id, User.role == Role.student)
            .order_by(User.display_name)
        )
    ).all()
    ids = [s.id for s in students]
    tasks = (
        (await session.scalars(select(PracticeTask).where(PracticeTask.student_id.in_(ids)))).all()
        if ids
        else []
    )
    by_student: dict[int, list[PracticeTask]] = defaultdict(list)
    for task in tasks:
        by_student[task.student_id].append(task)
    rows, seen = [], set()
    for s in students:
        summary = _summarise(by_student[s.id])
        seen.update(summary)
        rows.append(
            PupilMastery(
                id=s.id,
                name=short_name(s.display_name),
                topics={t: (m.level or "tried") for t, m in summary.items()},
            )
        )
    return ClassMastery(topics=[t for t in TOPICS if t in seen], students=rows)
