import { useEffect, useState } from 'react'
import { accounts, isAbortError, type BattleTopic, type ClassMastery, type Lang } from '../api'
import { CLASSROOM_COPY } from '../classroomCopy'
import { HOMEWORK_CHANGED } from './LessonReports'
import { TOPIC_GRADE, TOPIC_SECTION } from './PracticeScreen'

// The class's mastery map: students × drill topics, each cell the textbook level shown (A, B, C:
// two problems of it solved with no mistake), «·» if the student tried the topic but has no level
// yet, empty if not tried. Columns carry the textbook § so the teacher sees which paragraph lags;
// under each column one tap gives a drill to everyone without a level there.
// Below the map: do the hints work? Of the problems where a student saw the hint, how many they
// then solved themselves, overall and by topic.

const COPY = {
  ru: {
    title: 'Карта навыков по учебнику',
    lead: 'Уровень по тренировкам: A — базовый, B — средний, C — сложный. «·» — пробовал, но пока с ошибками. Кнопка под темой даёт тренировку всем, у кого по ней нет уровня (срок — 3 дня).',
    name: 'Ученик',
    none: 'Пока никто не тренировался — карта появится после первых тренировок.',
    error: 'Не удалось загрузить карту навыков.',
    grade: 'кл.',
    tried: 'пробовал, пока без уровня',
    notTried: 'не начинал',
    level: 'уровень',
    summary: (n: number, total: number) => `уровень есть у ${n} из ${total}`,
    give: (n: number) => `Дать · ${n}`,
    giveTitle: (topic: string, names: string) => `Тренировка «${topic}»: ${names}`,
    given: '✓ выдано',
    allDone: '✓ все',
    giveError: 'Не вышло',
    hintsTitle: 'Помогают ли подсказки',
    hintsLead: 'После первой ошибки ученик видит шаги решения без ответа. Здесь — сколько затем решили сами, а скольким понадобился полный разбор.',
    hintsMain: (solved: number, given: number, p: number) => `После подсказки решили сами ${solved} из ${given} задач — ${p}%.`,
    hintsRevealed: (n: number) => `Полный разбор понадобился ${n} раз.`,
    hintsNone: 'Подсказок пока не было — данные появятся, когда ученики начнут ошибаться в тренировках.',
    hintsTopic: (solved: number, given: number) => `${solved} из ${given}`,
  },
  kk: {
    title: 'Оқулық бойынша дағдылар картасы',
    lead: 'Жаттығу деңгейі: A — базалық, B — орта, C — күрделі. «·» — байқап көрді, әзірге қатемен. Тақырып астындағы батырма деңгейі жоқтардың бәріне жаттығу береді (мерзімі — 3 күн).',
    name: 'Оқушы',
    none: 'Әзірге ешкім жаттықпады — карта алғашқы жаттығулардан кейін пайда болады.',
    error: 'Дағдылар картасын жүктеу мүмкін болмады.',
    grade: 'сынып',
    tried: 'байқады, әзірге деңгейсіз',
    notTried: 'бастамаған',
    level: 'деңгей',
    summary: (n: number, total: number) => `${total} оқушының ${n}-де деңгей бар`,
    give: (n: number) => `Беру · ${n}`,
    giveTitle: (topic: string, names: string) => `«${topic}» жаттығуы: ${names}`,
    given: '✓ берілді',
    allDone: '✓ бәрі',
    giveError: 'Болмады',
    hintsTitle: 'Кеңестер көмектесе ме',
    hintsLead: 'Бірінші қатеден кейін оқушы жауапсыз шешу қадамдарын көреді. Мұнда — содан кейін қаншасы өзі шешті, қаншасына толық талдау керек болды.',
    hintsMain: (solved: number, given: number, p: number) => `Кеңестен кейін ${given} есептің ${solved}-ін өздері шешті — ${p}%.`,
    hintsRevealed: (n: number) => `Толық талдау ${n} рет керек болды.`,
    hintsNone: 'Әзірге кеңес болған жоқ — оқушылар жаттығуда қателесе бастағанда деректер пайда болады.',
    hintsTopic: (solved: number, given: number) => `${given}-ден ${solved}`,
  },
}

const CELL = {
  C: 'bg-[#16a36a] text-white',
  B: 'bg-[#7dd3a8] text-ink',
  A: 'bg-[#f5c542] text-ink',
  tried: 'bg-orange-100 text-orange-800',
} as const

const percent = (part: number, whole: number) => (whole ? Math.round((part / whole) * 100) : 0)
const inDays = (n: number) => new Date(Date.now() + n * 86_400_000).toISOString().slice(0, 10)

/** Under a column: a drill for everyone without a level on the topic (demo classmates excluded). */
function GiveDrill({ classId, topic, students, lang }: { classId: number; topic: BattleTopic; students: { id: number; name: string }[]; lang: Lang }) {
  const copy = COPY[lang]
  const [state, setState] = useState<'idle' | 'busy' | 'done' | 'error'>('idle')
  if (state === 'done') return <span role="status" className="block text-[11px] font-black text-emerald-700">{copy.given}</span>
  if (!students.length) return <span className="block text-[11px] font-black text-ink/45">{copy.allDone}</span>
  async function give() {
    setState('busy')
    try {
      await accounts.setHomework(classId, { kind: 'practice', target: topic, dueDate: inDays(3), studentIds: students.map((s) => s.id) })
      window.dispatchEvent(new Event(HOMEWORK_CHANGED))
      setState('done')
    } catch {
      setState('error')
    }
  }
  return (
    <button type="button" onClick={give} disabled={state === 'busy'}
      title={copy.giveTitle(CLASSROOM_COPY[lang].board.topics[topic], students.map((s) => s.name).join(', '))}
      className="w-full rounded-md border-2 border-ink bg-sun px-1 py-0.5 text-[11px] font-black whitespace-nowrap text-ink shadow-[0_2px_0_var(--shadow-ink)] active:translate-y-[1px] disabled:opacity-60">
      {state === 'error' ? copy.giveError : copy.give(students.length)}
    </button>
  )
}

/** The class's mastery and hint numbers, loaded once for the table and the hints block. */
export function useClassMastery(classId: number) {
  const [data, setData] = useState<ClassMastery | null>(null)
  const [failed, setFailed] = useState(false)
  useEffect(() => {
    const ctrl = new AbortController()
    setData(null); setFailed(false)
    accounts.classMastery(classId, ctrl.signal).then(setData, (err) => { if (!isAbortError(err)) setFailed(true) })
    return () => ctrl.abort()
  }, [classId])
  return { data, failed }
}

/** Students × topics with levels, a drill button under each topic. */
export function SkillMapTable({ classId, data, failed, lang }: { classId: number; data: ClassMastery | null; failed: boolean; lang: Lang }) {
  const copy = COPY[lang]
  const topics = CLASSROOM_COPY[lang].board.topics
  return (
    <div>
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
            <tfoot className="print:hidden">
              <tr>
                <td className="sticky left-0 bg-white" />
                {data.topics.map((t) => (
                  <td key={t} className="pt-1 text-center">
                    <GiveDrill classId={classId} topic={t} lang={lang}
                      students={data.students.filter((s) => s.id > 0 && (!s.topics[t] || s.topics[t] === 'tried'))} />
                  </td>
                ))}
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </div>
  )
}

/** Do the hints work: solved after the hint, overall and by topic. */
export function HintStatsBlock({ data, lang }: { data: ClassMastery | null; lang: Lang }) {
  const copy = COPY[lang]
  const topics = CLASSROOM_COPY[lang].board.topics
  if (!data) return null
  return (
    <div className="mt-4 rounded-xl bg-sky-50 p-3">
          <h4 className="font-black text-ink"><span aria-hidden>💡 </span>{copy.hintsTitle}</h4>
          <p className="text-xs font-semibold text-ink/65">{copy.hintsLead}</p>
          {data.hints.given === 0 ? (
            <p className="mt-2 text-sm font-semibold text-ink/75">{copy.hintsNone}</p>
          ) : (
            <>
              <p className="mt-2 font-black text-ink">
                {copy.hintsMain(data.hints.solvedAfter, data.hints.given, percent(data.hints.solvedAfter, data.hints.given))}{' '}
                <span className="font-bold text-ink/75">{copy.hintsRevealed(data.hints.revealed)}</span>
              </p>
              <ul className="mt-2 flex flex-col gap-1.5">
                {data.hintsByTopic.map((h) => {
                  const p = percent(h.solvedAfter, h.given)
                  return (
                    <li key={h.topic} className="flex flex-col gap-1 text-sm">
                      <span className="flex flex-wrap items-baseline justify-between gap-x-2">
                        <span className="min-w-0 font-bold text-ink">{topics[h.topic]}</span>
                        <span className="text-xs font-black text-ink/75 tabular-nums">{p}% <span className="font-bold text-ink/55">· {copy.hintsTopic(h.solvedAfter, h.given)}</span></span>
                      </span>
                      <span aria-hidden className="h-2.5 overflow-hidden rounded-full border border-ink/40 bg-white">
                        <span className={`block h-full ${p >= 60 ? 'bg-[#16a36a]' : p >= 40 ? 'bg-[#f5c542]' : 'bg-[#fb9a3c]'}`} style={{ width: `${p}%` }} />
                      </span>
                    </li>
                  )
                })}
              </ul>
            </>
          )}
    </div>
  )
}
