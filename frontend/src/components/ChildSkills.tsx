import { useEffect, useState } from 'react'
import { accounts, isAbortError, type ChildMastery, type Lang, type MasteryLevel } from '../api'
import { CLASSROOM_COPY } from '../classroomCopy'
import { CARD } from './AuthScreen'
import { TOPIC_GRADE, TOPIC_SECTION } from './PracticeScreen'

// The parent's view of the child's drills: each topic tried with its textbook level in plain words,
// and how many past mistakes are waiting for review (they come back after 1, 3 and 7 days).

const COPY = {
  ru: {
    title: 'Навыки по учебнику',
    lead: (name: string) => `Темы, которые ${name} тренирует, и уровень по учебнику. Уровень засчитывается, когда две задачи решены без ошибки.`,
    none: (name: string) => `${name} пока не решал(а) тренировки. Они в разделе «Тренировка» — пять коротких задач на тему.`,
    grade: 'кл.',
    level: { A: 'Уровень A — базовые задачи', B: 'Уровень B — задачи средней сложности', C: 'Уровень C — сложные задачи' } as Record<MasteryLevel, string>,
    tried: 'Пока учится — бывают ошибки',
    solved: (clean: number, tried: number) => `без ошибки ${clean} из ${tried}`,
    repeatDue: (n: number) => `🔁 ${n} ${n === 1 ? 'задача ждёт' : n < 5 ? 'задачи ждут' : 'задач ждут'} повторения — ребёнок увидит их на главной странице.`,
    repeatLater: (n: number) => `🔁 Ошибки возвращаются на повторение через 1, 3 и 7 дней. Скоро вернутся: ${n}.`,
    error: 'Не удалось загрузить навыки.',
  },
  kk: {
    title: 'Оқулық бойынша дағдылар',
    lead: (name: string) => `${name} жаттығып жүрген тақырыптар және оқулық бойынша деңгейі. Екі есеп қатесіз шығарылса, деңгей есептеледі.`,
    none: (name: string) => `${name} әзірге жаттығу шығарған жоқ. Олар «Жаттығу» бөлімінде — тақырыпқа бес қысқа есеп.`,
    grade: 'сынып',
    level: { A: 'A деңгейі — базалық есептер', B: 'B деңгейі — орташа есептер', C: 'C деңгейі — күрделі есептер' } as Record<MasteryLevel, string>,
    tried: 'Әзірге үйренуде — қателер болады',
    solved: (clean: number, tried: number) => `${tried} есептің ${clean}-і қатесіз`,
    repeatDue: (n: number) => `🔁 Қайталауды ${n} есеп күтіп тұр — бала оларды басты бетте көреді.`,
    repeatLater: (n: number) => `🔁 Қателер 1, 3 және 7 күннен кейін қайталауға оралады. Жақында оралады: ${n}.`,
    error: 'Дағдыларды жүктеу мүмкін болмады.',
  },
}

const BADGE: Record<MasteryLevel, string> = { A: 'bg-[#f5c542] text-ink', B: 'bg-[#7dd3a8] text-ink', C: 'bg-[#16a36a] text-white' }

export function ChildSkills({ childId, childName, lang }: { childId: number; childName: string; lang: Lang }) {
  const copy = COPY[lang]
  const topics = CLASSROOM_COPY[lang].board.topics
  const [data, setData] = useState<ChildMastery | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const ctrl = new AbortController()
    accounts.childMastery(childId, ctrl.signal).then(setData, (err) => { if (!isAbortError(err)) setFailed(true) })
    return () => ctrl.abort()
  }, [childId])
  if (failed) return <section className={CARD}><p role="alert" className="font-bold text-rose-700">{copy.error}</p></section>
  if (!data) return null
  return (
    <section className={CARD}>
      <h3 className="text-xl font-black text-ink"><span aria-hidden>🗺️ </span>{copy.title}</h3>
      {data.topics.length === 0 ? (
        <p className="mt-2 font-semibold text-ink/80">{copy.none(childName)}</p>
      ) : (
        <>
          <p className="mt-1 text-sm font-semibold text-ink/70">{copy.lead(childName)}</p>
          <ul className="mt-3 flex flex-col gap-2">
            {data.topics.map((m) => (
              <li key={m.topic} className="flex items-center gap-3 rounded-xl border-2 border-ink/15 px-3 py-2">
                <span aria-hidden className={`grid size-9 shrink-0 place-items-center rounded-lg border-2 border-ink font-black ${m.level ? BADGE[m.level] : 'bg-orange-100 text-orange-800'}`}>{m.level ?? '·'}</span>
                <span className="min-w-0">
                  <span className="block font-black text-ink">{topics[m.topic]} <span className="text-xs font-bold text-ink/55">{TOPIC_GRADE[m.topic]} {copy.grade}{TOPIC_SECTION[m.topic] ? ` · ${TOPIC_SECTION[m.topic]}` : ''}</span></span>
                  <span className="block text-sm font-semibold text-ink/75">{m.level ? copy.level[m.level] : copy.tried} · {copy.solved(m.clean, m.tried)}</span>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
      {data.repeat.due > 0 && <p className="mt-3 rounded-xl bg-violet-50 px-3 py-2 text-sm font-bold text-ink">{copy.repeatDue(data.repeat.due)}</p>}
      {data.repeat.due === 0 && data.repeat.upcoming > 0 && <p className="mt-3 text-sm font-semibold text-ink/70">{copy.repeatLater(data.repeat.upcoming)}</p>}
    </section>
  )
}
