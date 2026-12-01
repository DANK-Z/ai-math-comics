import { useEffect, useState } from 'react'
import { accounts, isAbortError, type ClassMastery, type Lang } from '../api'
import { CLASSROOM_COPY } from '../classroomCopy'
import { TOPIC_GRADE, TOPIC_SECTION } from './PracticeScreen'

// The class's mastery map: students × drill topics, each cell the textbook level shown (A, B, C:
// two problems of it solved with no mistake), «·» if the student tried the topic but has no level
// yet, empty if not tried. Columns carry the textbook § so the teacher sees which paragraph lags.

const COPY = {
  ru: {
    title: 'Карта навыков по учебнику',
    lead: 'Уровень по тренировкам: A — базовый, B — средний, C — сложный. «·» — пробовал, но пока с ошибками.',
    name: 'Ученик',
    none: 'Пока никто не тренировался — карта появится после первых тренировок.',
    error: 'Не удалось загрузить карту навыков.',
    grade: 'кл.',
    tried: 'пробовал, пока без уровня',
    notTried: 'не начинал',
    level: 'уровень',
    summary: (n: number, total: number) => `уровень есть у ${n} из ${total}`,
  },
  kk: {
    title: 'Оқулық бойынша дағдылар картасы',
    lead: 'Жаттығу деңгейі: A — базалық, B — орта, C — күрделі. «·» — байқап көрді, әзірге қатемен.',
    name: 'Оқушы',
    none: 'Әзірге ешкім жаттықпады — карта алғашқы жаттығулардан кейін пайда болады.',
    error: 'Дағдылар картасын жүктеу мүмкін болмады.',
    grade: 'сынып',
    tried: 'байқады, әзірге деңгейсіз',
    notTried: 'бастамаған',
    level: 'деңгей',
    summary: (n: number, total: number) => `${total} оқушының ${n}-де деңгей бар`,
  },
}

const CELL = {
  C: 'bg-[#16a36a] text-white',
  B: 'bg-[#7dd3a8] text-ink',
  A: 'bg-[#f5c542] text-ink',
  tried: 'bg-orange-100 text-orange-800',
} as const

export function MasteryHeatmap({ classId, lang }: { classId: number; lang: Lang }) {
  const copy = COPY[lang]
  const topics = CLASSROOM_COPY[lang].board.topics
  const [data, setData] = useState<ClassMastery | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const ctrl = new AbortController()
    setData(null); setFailed(false)
    accounts.classMastery(classId, ctrl.signal).then(setData, (err) => { if (!isAbortError(err)) setFailed(true) })
    return () => ctrl.abort()
  }, [classId])

  return (
    <div className="mt-4 rounded-xl border-2 border-ink/20 p-3">
      <h3 className="font-black text-ink"><span aria-hidden>🗺️ </span>{copy.title}</h3>
      <p className="text-xs font-semibold text-ink/65">{copy.lead}</p>
      {failed && <p role="alert" className="mt-2 font-bold text-rose-700">{copy.error}</p>}
      {data && !data.topics.length && <p className="mt-2 font-semibold text-ink/70">{copy.none}</p>}
      {data && data.topics.length > 0 && (
        <div className="relative mt-2 max-w-full overflow-x-auto">
          <table className="border-separate border-spacing-0.5 text-sm">
            <thead>
              <tr>
                <th scope="col" className="sticky left-0 bg-white px-1 text-left align-bottom text-xs font-black text-ink/70">{copy.name}</th>
                {data.topics.map((t) => {
                  const reached = data.students.filter((s) => { const v = s.topics[t]; return v && v !== 'tried' }).length
                  return (
                    <th key={t} scope="col" className="w-16 min-w-16 px-0.5 align-bottom text-[11px] leading-tight font-black text-ink" title={copy.summary(reached, data.students.length)}>
                      {topics[t]}
                      <span className="block font-bold text-ink/55">{TOPIC_SECTION[t] ?? `${TOPIC_GRADE[t]} ${copy.grade}`}</span>
                    </th>
                  )
                })}
              </tr>
            </thead>
            <tbody>
              {data.students.map((s) => (
                <tr key={s.id}>
                  <th scope="row" className="sticky left-0 bg-white pr-2 text-left font-black whitespace-nowrap text-ink">{s.name}</th>
                  {data.topics.map((t) => {
                    const v = s.topics[t]
                    const label = !v ? copy.notTried : v === 'tried' ? copy.tried : `${copy.level} ${v}`
                    return (
                      <td key={t} className={`h-8 rounded-md text-center font-black ${v ? CELL[v] : 'bg-ink/5 text-ink/30'}`} title={`${s.name} · ${topics[t]}: ${label}`}>
                        <span aria-hidden>{!v ? '' : v === 'tried' ? '·' : v}</span>
                        <span className="sr-only">{label}</span>
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
