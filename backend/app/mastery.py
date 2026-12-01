"""Mastery by topic: the level (A, B, C) a student has shown in drills, for them and the class.

A level counts once the student solved two problems of it (or harder) without a mistake; the topics
without levels count at A. Drills, reviews and the daily task all count (every PracticeTask).

The class view also measures the hints: of the problems where a student got the hint (one wrong
answer), how many they then solved themselves, and how many needed the full solution.
"""

from collections import defaultdict
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import func, select

from .auth import Session, current_student, current_teacher
from .classroom import own_class
from .db import PracticeTask, ReviewItem, Role, User
from .family import current_parent, linked_child
from .practice import TOPICS, ReviewStatus, today
from .presence import short_name

router = APIRouter(prefix="/api")
Student = Annotated[User, Depends(current_student)]
Teacher = Annotated[User, Depends(current_teacher)]
Parent = Annotated[User, Depends(current_parent)]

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


class HintStats(BaseModel):
    given: int  # closed problems where the student saw the hint (a wrong first answer)
    solvedAfter: int  # ...and then solved it themselves
    revealed: int  # ...and needed the whole solution


class TopicHints(HintStats):
    topic: str


class ClassMastery(BaseModel):
    topics: list[str]
    students: list[PupilMastery]
    hints: HintStats
    hintsByTopic: list[TopicHints]


class ChildMastery(BaseModel):
    topics: list[TopicMastery]
    repeat: ReviewStatus


def _hints(tasks: list[PracticeTask]) -> tuple[HintStats, list[TopicHints]]:
    per: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for task in tasks:
        if task.topic not in TOPICS or not task.misses:
            continue
        if task.revealed_at is not None:
            per[task.topic][0] += 1
            per[task.topic][2] += 1
        elif task.solved_at is not None:
            per[task.topic][0] += 1
            per[task.topic][1] += 1
    by_topic = [
        TopicHints(topic=t, given=g, solvedAfter=a, revealed=r)
        for t in TOPICS
        if t in per
        for g, a, r in [per[t]]
    ]
    total = HintStats(
        given=sum(h.given for h in by_topic),
        solvedAfter=sum(h.solvedAfter for h in by_topic),
        revealed=sum(h.revealed for h in by_topic),
    )
    return total, by_topic


async def _repeat(session, student_id: int) -> ReviewStatus:
    open_items = (
        select(func.count())
        .select_from(ReviewItem)
        .where(ReviewItem.student_id == student_id, ReviewItem.done_at.is_(None))
    )
    due = await session.scalar(open_items.where(ReviewItem.due_on <= today()))
    upcoming = await session.scalar(open_items.where(ReviewItem.due_on > today()))
    return ReviewStatus(due=due or 0, upcoming=upcoming or 0)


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
    hints, by_topic = _hints(list(tasks))
    return ClassMastery(
        topics=[t for t in TOPICS if t in seen], students=rows, hints=hints, hintsByTopic=by_topic
    )


@router.get("/parent/children/{student_id}/mastery", response_model=ChildMastery)
async def child_mastery(student_id: int, user: Parent, session: Session, response: Response):
    response.headers["Cache-Control"] = "no-store"
    child = await linked_child(session, user, student_id)
    tasks = (
        await session.scalars(select(PracticeTask).where(PracticeTask.student_id == child.id))
    ).all()
    summary = _summarise(list(tasks))
    return ChildMastery(
        topics=[summary[t] for t in TOPICS if t in summary], repeat=await _repeat(session, child.id)
    )
