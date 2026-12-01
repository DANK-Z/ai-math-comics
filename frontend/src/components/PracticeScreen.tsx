import { useEffect, useId, useRef, useState, type FormEvent } from 'react'
import { accounts, isAbortError, type BattleTopic, type Lang, type MasteryLevel, type PracticeTask, type RepeatStatus, type TopicMastery, type WeakSpot } from '../api'
import { useAccount } from '../account'
import { skillCopy } from '../accountCopy'
import { CLASSROOM_COPY } from '../classroomCopy'
import { SECTION_HREFS } from '../route'
import { CARD, PRIMARY, SECONDARY } from './AuthScreen'
import { PifikSprite } from './PifikSprite'
import { RichText } from './RichText'

// Review drill: five server-checked problems on one topic (or one skill a student keeps missing).
// Reached from the home page («Повтори слабое место»), from a chapter after two wrong answers,
// and from the topic list here.

/** The grade where the topic is taught (Abylkasymova's textbook) and the topics added for its gaps. */
export const TOPIC_GRADE: Record<BattleTopic, 5 | 6> = { fractions: 5, addfractions: 5, equations: 5, decimals: 5, decimalops: 5, gcd: 5, parts: 6, negatives: 6, linear: 6, jointwork: 5, fractionof: 5, fractionstory: 5, decimalstory: 5 }
const NEW_TOPICS: readonly BattleTopic[] = ['addfractions', 'negatives', 'linear', 'decimalops', 'jointwork', 'fractionof', 'fractionstory', 'decimalstory']
/** The textbook paragraphs a topic drills (Abylkasymova, «Мектеп»). */
export const TOPIC_SECTION: Partial<Record<BattleTopic, string>> = { addfractions: '§ 21–25', decimalops: '§ 35–41', negatives: '§ 9–21', linear: '§ 27–31', jointwork: '§ 30', fractionof: '§ 29', fractionstory: '§ 21–25', decimalstory: '§ 35–42' }
export const PRACTICE_TOPICS: readonly BattleTopic[] = ['fractions', 'addfractions', 'equations', 'decimals', 'decimalops', 'gcd', 'parts', 'negatives', 'linear', 'jointwork', 'fractionof', 'fractionstory', 'decimalstory']

export const REPEAT_HREF = '#/practice/repeat'

export function practiceHref(topic: BattleTopic, skill?: string | null) {
  return `#/practice/${topic}${skill ? `?skill=${encodeURIComponent(skill)}` : ''}`
}

export const PRACTICE_COPY = {
  ru: {
    title: 'Тренировка',
    lead: 'Пять коротких задач на одну тему. Пифик проверяет каждую — ошибся, попробуй ещё раз.',
    pick: 'Выбери тему',
    signIn: 'Войди как ученик, чтобы тренироваться: ответы проверяет сервер.',
    progress: (n: number, total: number) => `Задача ${n} из ${total}`,
    answer: 'Твой ответ',
    check: 'Проверить',
    checking: 'Проверяем…',
    done: 'Тренировка пройдена! Тема закреплена.',
    again: 'Ещё 5 задач',
    other: 'Другая тема',
    home: 'На главную',
    error: 'Нет связи. Попробуй ещё раз.',
    weakTitle: 'Повтори слабое место',
    weakText: (skill: string, n: number) => `В боях с боссами ты ${n} раз ошибся в теме «${skill}». Пять задач — и тема закреплена.`,
    weakGo: 'Тренироваться',
    chapterTitle: 'Давай потренируемся?',
    chapterText: (topic: string) => `Пифик: «Эта задача пока не поддаётся. Реши пять похожих задач на тему «${topic}» — и возвращайся».`,
    chapterGo: 'К тренировке',
    level: 'Уровень',
    levelUp: (lv: string) => `Уровень ${lv}! Задачи станут чуть сложнее.`,
    hintTitle: 'Как решать',
    solutionTitle: 'Разбор решения',
    solutionNote: 'Такая задача вернётся завтра — для повторения.',
    next: 'Следующая задача',
    finish: 'Завершить',
    repeatTitle: 'Повторение',
    repeatLead: 'Задачи, в которых ты ошибался, возвращаются через 1, 3 и 7 дней — так тема запоминается надолго.',
    repeatBadge: 'повторение',
    repeatDone: 'Повторение пройдено! Эти темы вернутся позже — для закрепления.',
    repeatNone: 'Сейчас повторять нечего. Ошибки из тренировок вернутся сюда через день.',
    repeatCard: (n: number) => `${n} ${n === 1 ? 'задача ждёт' : n < 5 ? 'задачи ждут' : 'задач ждут'} повторения`,
    repeatUpcoming: (n: number) => `Скоро вернутся на повторение: ${n}`,
    repeatGo: 'Повторить',
    mapTitle: 'Карта навыков',
    mapLead: 'Уровень по учебнику: A — базовый, B — средний, C — сложный. Уровень засчитан, когда две задачи решены без ошибки.',
    mapNone: 'ещё не начата',
    mapTried: 'в процессе',
  },
  kk: {
    title: 'Жаттығу',
    lead: 'Бір тақырыпқа бес қысқа есеп. Пифик әрқайсысын тексереді — қателессең, қайта көр.',
    pick: 'Тақырып таңда',
    signIn: 'Жаттығу үшін оқушы ретінде кір: жауаптарды сервер тексереді.',
    progress: (n: number, total: number) => `${total} есептің ${n}-і`,
    answer: 'Жауабың',
    check: 'Тексеру',
    checking: 'Тексеріп жатырмыз…',
    done: 'Жаттығу аяқталды! Тақырып бекітілді.',
    again: 'Тағы 5 есеп',
    other: 'Басқа тақырып',
    home: 'Басты бетке',
    error: 'Байланыс жоқ. Қайта көр.',
    weakTitle: 'Әлсіз тұсыңды қайтала',
    weakText: (skill: string, n: number) => `Босспен шайқаста сен «${skill}» тақырыбында ${n} рет қателестің. Бес есеп — және тақырып бекітіледі.`,
    weakGo: 'Жаттығу',
    chapterTitle: 'Жаттығайық па?',
    chapterText: (topic: string) => `Пифик: «Бұл есеп әзірге көнбей тұр. «${topic}» тақырыбына бес ұқсас есеп шығар да, қайта орал».`,
    chapterGo: 'Жаттығуға',
    level: 'Деңгей',
    levelUp: (lv: string) => `${lv} деңгейі! Есептер сәл қиындайды.`,
    hintTitle: 'Қалай шешеміз',
    solutionTitle: 'Шешімін талдау',
    solutionNote: 'Мұндай есеп ертең қайталау үшін оралады.',
    next: 'Келесі есеп',
    finish: 'Аяқтау',
    repeatTitle: 'Қайталау',
    repeatLead: 'Қателескен есептерің 1, 3 және 7 күннен кейін оралады — тақырып ұзаққа есте қалады.',
    repeatBadge: 'қайталау',
    repeatDone: 'Қайталау аяқталды! Бұл тақырыптар бекіту үшін кейін тағы оралады.',
    repeatNone: 'Қазір қайталайтын ештеңе жоқ. Жаттығудағы қателер бір күннен кейін осында оралады.',
    repeatCard: (n: number) => `Қайталауды ${n} есеп күтіп тұр`,
    repeatUpcoming: (n: number) => `Жақында қайталауға оралады: ${n}`,
    repeatGo: 'Қайталау',
    mapTitle: 'Дағдылар картасы',
    mapLead: 'Оқулық бойынша деңгей: A — базалық, B — орта, C — күрделі. Екі есеп қатесіз шығарылса, деңгей есептеледі.',
    mapNone: 'әлі басталмаған',
    mapTried: 'үдерісте',
  },
}

/** Home page: the student's weakest skill from boss fights, with a drill on it. */
export function WeakSpotCard({ lang }: { lang: Lang }) {
  const copy = PRACTICE_COPY[lang]
  const user = useAccount().user
  const student = user?.role === 'student'
  const [weak, setWeak] = useState<WeakSpot | null>(null)
  useEffect(() => {
    if (!student) return
    const ctrl = new AbortController()
    accounts.weakSpot(ctrl.signal).then(setWeak, (err) => { if (!isAbortError(err)) setWeak(null) })
    return () => ctrl.abort()
  }, [student])
  if (!student || !weak) return null
  const skill = skillCopy(lang, weak.skill)?.review ?? CLASSROOM_COPY[lang].board.topics[weak.topic]
  return (
    <section className="rounded-2xl border-[3px] border-ink bg-[linear-gradient(135deg,#fff4d1,#ffe4ec)] p-3 shadow-[0_4px_0_var(--shadow-ink)] sm:p-4">
      <h2 className="flex items-center gap-2 text-lg font-black text-ink"><span aria-hidden>🎯</span>{copy.weakTitle}</h2>
      <p className="mt-1 text-sm leading-snug font-semibold text-ink/85">{copy.weakText(skill, weak.mistakes)}</p>
      <a href={practiceHref(weak.topic, weak.skill)} className={`${PRIMARY} mt-2`}>{copy.weakGo} →</a>
    </section>
  )
}

/** Under a chapter's exercise after two wrong answers: a drill on the chapter's topic. */
export function ChapterPracticeHint({ lang, topic }: { lang: Lang; topic: BattleTopic }) {
  const copy = PRACTICE_COPY[lang]
  return (
    <aside className="flex items-start gap-3 rounded-2xl border-[3px] border-ink bg-cream p-3 shadow-[0_3px_0_var(--shadow-ink)]">
      <PifikSprite className="w-12 shrink-0 rounded-xl border-2 border-ink bg-sky-100" />
      <div className="min-w-0">
        <p className="font-black text-ink">{copy.chapterTitle}</p>
        <p className="mt-0.5 text-sm leading-snug font-semibold text-ink/85">{copy.chapterText(CLASSROOM_COPY[lang].board.topics[topic])}</p>
        <a href={practiceHref(topic)} className={`${SECONDARY} mt-2`}>{copy.chapterGo} →</a>
      </div>
    </aside>
  )
}

/** Home page: mistakes due for review (they come back after 1, 3 and 7 days). */
export function RepeatCard({ lang }: { lang: Lang }) {
  const copy = PRACTICE_COPY[lang]
  const student = useAccount().user?.role === 'student'
  const [status, setStatus] = useState<RepeatStatus | null>(null)
  useEffect(() => {
    if (!student) return
    const ctrl = new AbortController()
    accounts.repeatStatus(ctrl.signal).then(setStatus, (err) => { if (!isAbortError(err)) setStatus(null) })
    return () => ctrl.abort()
  }, [student])
  if (!student || !status?.due) return null
  return (
    <section className="rounded-2xl border-[3px] border-ink bg-[linear-gradient(135deg,#e0f2fe,#ede9fe)] p-3 shadow-[0_4px_0_var(--shadow-ink)] sm:p-4">
      <h2 className="flex items-center gap-2 text-lg font-black text-ink"><span aria-hidden>🔁</span>{copy.repeatTitle}</h2>
      <p className="mt-1 text-sm leading-snug font-semibold text-ink/85">{copy.repeatCard(status.due)}</p>
      <a href={REPEAT_HREF} className={`${PRIMARY} mt-2`}>{copy.repeatGo} →</a>
    </section>
  )
}

const LEVELS: readonly MasteryLevel[] = ['A', 'B', 'C']

/** Three pips, A B C, filled up to the level shown. */
function LevelPips({ level, label }: { level: MasteryLevel | null; label: string }) {
  const reached = level ? LEVELS.indexOf(level) : -1
  return (
    <span className="flex shrink-0 gap-0.5" role="img" aria-label={label}>
      {LEVELS.map((lv, i) => (
        <span key={lv} aria-hidden className={`grid size-6 place-items-center rounded-md border-2 border-ink text-[11px] font-black ${i <= reached ? 'bg-emerald-400 text-ink' : 'bg-white text-ink/35'}`}>{lv}</span>
      ))}
    </span>
  )
}

/** #/practice, #/practice/{topic} and #/practice/repeat: pick a topic, then solve five problems. */
export function PracticeScreen({ lang, topic, skill }: { lang: Lang; topic: BattleTopic | 'repeat' | null; skill: string | null }) {
  const copy = PRACTICE_COPY[lang]
  const topics = CLASSROOM_COPY[lang].board.topics
  const student = useAccount().user?.role === 'student'
  const [mastery, setMastery] = useState<Partial<Record<BattleTopic, TopicMastery>>>({})
  const [repeat, setRepeat] = useState<RepeatStatus | null>(null)
  useEffect(() => {
    if (!student || topic) return
    const ctrl = new AbortController()
    accounts.myMastery(ctrl.signal).then((list) => setMastery(Object.fromEntries(list.map((m) => [m.topic, m]))), () => {})
    accounts.repeatStatus(ctrl.signal).then(setRepeat, () => {})
    return () => ctrl.abort()
  }, [student, topic])
  const title = topic === 'repeat' ? copy.repeatTitle : topic ? skillCopy(lang, skill)?.review ?? topics[topic] : null
  const header = (
    <div>
      <h1 className="text-3xl font-black text-ink">{copy.title}{title && <span className="text-brand-dark"> · {title}</span>}</h1>
      <p className="mt-1 font-semibold text-ink/80">{topic === 'repeat' ? copy.repeatLead : copy.lead}</p>
    </div>
  )
  if (!student) {
    return <div className="flex max-w-2xl flex-col gap-4">{header}<p className={`${CARD} font-bold`}>{copy.signIn}</p><a href={SECTION_HREFS.login} className={`${PRIMARY} self-start`}>→</a></div>
  }
  if (!topic) {
    return (
      <div className="flex max-w-2xl flex-col gap-4">
        {header}
        {!!repeat?.due && (
          <a href={REPEAT_HREF} className="flex items-center justify-between gap-2 rounded-2xl border-[3px] border-ink bg-[linear-gradient(135deg,#e0f2fe,#ede9fe)] p-3 font-black text-ink shadow-[0_3px_0_var(--shadow-ink)] hover:brightness-105">
            <span><span aria-hidden>🔁 </span>{copy.repeatCard(repeat.due)}</span><span aria-hidden>→</span>
          </a>
        )}
        {!repeat?.due && !!repeat?.upcoming && <p className="text-sm font-bold text-ink/70"><span aria-hidden>🔁 </span>{copy.repeatUpcoming(repeat.upcoming)}</p>}
        <section className={CARD}>
          <h2 className="text-lg font-black">{copy.pick} <span className="text-ink/50">·</span> {copy.mapTitle}</h2>
          <p className="mt-1 text-sm font-semibold text-ink/70">{copy.mapLead}</p>
          <ul className="mt-3 grid gap-2 sm:grid-cols-2">
            {PRACTICE_TOPICS.map((t) => {
              const m = mastery[t]
              const state = m?.level ? `${copy.level} ${m.level}` : m ? copy.mapTried : copy.mapNone
              return (
                <li key={t} className="min-w-0">
                  <a href={practiceHref(t)} className="flex min-h-14 w-full items-center justify-between gap-2 rounded-xl border-[3px] border-ink bg-white px-3 py-2 text-left font-black text-ink shadow-[0_3px_0_var(--shadow-ink)] hover:bg-sky focus-visible:outline-3 focus-visible:outline-offset-2 focus-visible:outline-brand">
                    <span className="min-w-0">
                      {topics[t]}
                      <span className="mt-1 flex flex-wrap gap-1 text-[11px] font-black">
                        <span className="rounded bg-sky-100 px-1.5 text-ink/75">{TOPIC_GRADE[t]} {lang === 'kk' ? 'сынып' : 'кл.'}{TOPIC_SECTION[t] ? ` · ${TOPIC_SECTION[t]}` : ''}</span>
                        {NEW_TOPICS.includes(t) && !m && <span className="rounded bg-sun px-1.5 text-ink">{lang === 'kk' ? 'жаңа' : 'новое'}</span>}
                        {m && !m.level && <span className="rounded bg-amber-100 px-1.5 text-ink/75">{copy.mapTried}</span>}
                      </span>
                    </span>
                    <LevelPips level={m?.level ?? null} label={state} />
                  </a>
                </li>
              )
            })}
          </ul>
        </section>
      </div>
    )
  }
  return <div className="flex max-w-2xl flex-col gap-4">{header}<Drill key={`${topic}-${skill}`} lang={lang} topic={topic} skill={skill} /></div>
}

function Steps({ steps, answer }: { steps: string[]; answer?: boolean }) {
  return (
    <ol className="flex flex-col gap-1.5">
      {steps.map((step, i) => (
        <li key={i} className={`flex gap-2 rounded-lg px-2 py-1 leading-snug font-semibold ${answer && i === steps.length - 1 ? 'bg-emerald-100 font-black text-emerald-900' : 'bg-white/70 text-ink'}`}>
          <span aria-hidden className="grid size-6 shrink-0 place-items-center rounded-full border-2 border-ink bg-sun text-xs font-black text-ink">{i + 1}</span>
          <span className="min-w-0 pt-0.5"><RichText text={step} /></span>
        </li>
      ))}
    </ol>
  )
}

function Drill({ lang, topic, skill }: { lang: Lang; topic: BattleTopic | 'repeat'; skill: string | null }) {
  const copy = PRACTICE_COPY[lang]
  const hints = CLASSROOM_COPY[lang].battle
  const [task, setTask] = useState<PracticeTask | null>(null)
  const [solved, setSolved] = useState(0)
  const [done, setDone] = useState(false)
  const [run, setRun] = useState(0)
  const [answer, setAnswer] = useState('')
  const [busy, setBusy] = useState(false)
  const [feedback, setFeedback] = useState<{ status: string; message: string } | null>(null)
  const [hint, setHint] = useState<string[] | null>(null)
  // After the second wrong answer: the worked solution, then «next» shows the following task.
  const [solution, setSolution] = useState<{ prompt: string; steps: string[]; next: PracticeTask | null } | null>(null)
  const [failed, setFailed] = useState<'error' | 'none' | null>(null)
  const input = useRef<HTMLInputElement>(null)
  const nextButton = useRef<HTMLButtonElement>(null)
  const id = useId()
  const review = topic === 'repeat'

  useEffect(() => {
    let live = true
    setTask(null); setSolved(0); setDone(false); setFeedback(null); setHint(null); setSolution(null); setFailed(null)
    const start = topic === 'repeat' ? accounts.startRepeat(lang) : accounts.startPractice({ topic, skill, lang })
    start.then(
      (t) => { if (live) setTask(t) },
      (err: { status?: number }) => { if (live) setFailed(err?.status === 404 && topic === 'repeat' ? 'none' : 'error') },
    )
    return () => { live = false }
    // Language changes keep the current drill; a new run starts a fresh one.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [topic, skill, run])

  useEffect(() => { if (solution) nextButton.current?.focus() }, [solution])

  async function submit(e: FormEvent) {
    e.preventDefault()
    if (!task || busy || !answer.trim()) return
    setBusy(true)
    try {
      const result = await accounts.answerPractice({ taskId: task.id, answer, lang })
      setSolved(result.solved)
      if (result.revealed) {
        setFeedback({ status: 'incorrect', message: result.message })
        setSolution({ prompt: task.prompt, steps: result.steps ?? [], next: result.next ?? null })
        setHint(null)
        setAnswer('')
        return
      }
      const nextLevel = result.status === 'correct' ? result.next?.level : null
      const up = !!nextLevel && !!task.level && nextLevel > task.level
      setFeedback({ status: result.status, message: up ? `${result.message} ${copy.levelUp(nextLevel)}` : result.message })
      if (result.status === 'incorrect' && result.steps?.length) setHint(result.steps)
      if (result.status === 'correct') { setAnswer(''); setHint(null) }
      if (result.next) setTask(result.next)
      else if (result.status === 'correct') setDone(true)
    } catch {
      setFeedback({ status: 'invalid', message: copy.error })
    } finally {
      setBusy(false)
      input.current?.focus()
    }
  }

  function goOn() {
    const next = solution?.next
    setSolution(null)
    setFeedback(null)
    if (next) setTask(next)
    else setDone(true)
  }

  if (failed === 'none') {
    return (
      <section className={CARD}>
        <p className="font-bold text-ink/85"><span aria-hidden>🌱 </span>{copy.repeatNone}</p>
        <a href="#/practice" className={`${SECONDARY} mt-3`}>{copy.other}</a>
      </section>
    )
  }
  if (failed) return <p role="alert" className="font-bold text-rose-700">{copy.error}</p>
  if (!task) return <p aria-busy="true" className="py-6 text-center font-bold text-ink/60">…</p>
  return (
    <section className={CARD} aria-labelledby={`${id}-title`}>
      <ol aria-hidden className="flex gap-1.5">
        {Array.from({ length: task.total }, (_, i) => (
          <li key={i} className={`h-3 flex-1 rounded-full border-2 border-ink ${i < solved ? 'bg-emerald-400' : i === solved && !done ? 'bg-sun' : 'bg-white'}`} />
        ))}
      </ol>
      {done ? (
        <div className="mt-4">
          <p className="rounded-xl bg-emerald-100 p-3 text-lg font-black text-emerald-900"><span aria-hidden>🏆 </span>{review ? copy.repeatDone : copy.done}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {!review && <button type="button" className={PRIMARY} onClick={() => setRun((n) => n + 1)}>{copy.again}</button>}
            <a href="#/practice" className={review ? PRIMARY : SECONDARY}>{copy.other}</a>
            <a href={SECTION_HREFS.map} className={SECONDARY}>{copy.home}</a>
          </div>
        </div>
      ) : solution ? (
        <div className="mt-4 flex flex-col gap-3">
          <p aria-live="polite" className="font-black text-rose-700">{feedback?.message}</p>
          <div className="rounded-xl border-2 border-ink/20 bg-sky-50 p-3">
            <h2 id={`${id}-title`} className="text-sm font-black text-ink/70"><span aria-hidden>📖 </span>{copy.solutionTitle}</h2>
            <p className="mt-1 mb-2 text-sm leading-snug font-bold text-ink/75"><RichText text={solution.prompt} /></p>
            <Steps steps={solution.steps} answer />
          </div>
          {!review && <p className="text-sm font-semibold text-ink/70"><span aria-hidden>🔁 </span>{copy.solutionNote}</p>}
          <button ref={nextButton} type="button" className={`${PRIMARY} self-start`} onClick={goOn}>{solution.next ? copy.next : copy.finish} →</button>
        </div>
      ) : (
        <form onSubmit={submit} className="mt-4 flex flex-col gap-3">
          <h2 id={`${id}-title`} className="flex flex-wrap items-center gap-2 text-sm font-black text-ink/70">
            {copy.progress(task.number, task.total)}
            {task.level && <span className="rounded bg-sun px-1.5 text-ink">{copy.level} {task.level}</span>}
            {task.review && <span className="rounded bg-violet-200 px-1.5 text-ink"><span aria-hidden>🔁 </span>{copy.repeatBadge}</span>}
            {review && <span className="rounded bg-sky-100 px-1.5 text-ink/75">{CLASSROOM_COPY[lang].board.topics[task.topic]}</span>}
          </h2>
          <p className="text-lg leading-snug font-extrabold text-ink"><RichText text={task.prompt} /></p>
          {hint && (
            <div className="rounded-xl border-2 border-ink/20 bg-amber-50 p-3">
              <p className="mb-2 text-sm font-black text-ink/75"><span aria-hidden>💡 </span>{copy.hintTitle}</p>
              <Steps steps={hint} />
            </div>
          )}
          <label htmlFor={`${id}-answer`} className="text-sm font-black text-ink/80">{copy.answer}</label>
          <div className="flex gap-2">
            <input
              ref={input}
              id={`${id}-answer`}
              value={answer}
              onChange={(e) => setAnswer(e.target.value)}
              autoComplete="off"
              autoFocus
              inputMode={task.answerFormat === 'fraction' || task.answerFormat === 'signed' ? 'text' : task.answerFormat === 'decimal' ? 'decimal' : 'numeric'}
              placeholder={task.answerFormat === 'fraction' ? hints.fractionHint : task.answerFormat === 'decimal' ? hints.decimalHint : task.answerFormat === 'signed' ? hints.signedHint : hints.wholeHint}
              aria-invalid={feedback?.status === 'incorrect' || undefined}
              className="min-h-12 w-full min-w-0 flex-1 rounded-xl border-[3px] border-ink bg-white px-3 font-mono text-2xl font-bold tabular-nums outline-none placeholder:font-sans placeholder:text-base placeholder:font-semibold focus-visible:ring-4 focus-visible:ring-sun aria-invalid:border-rose-600 aria-invalid:bg-rose-50"
            />
            <button type="submit" disabled={busy || !answer.trim()} className={`${PRIMARY} shrink-0`}>{busy ? copy.checking : copy.check}</button>
          </div>
          <p aria-live="polite" className={`min-h-6 font-black ${feedback?.status === 'correct' ? 'text-emerald-700' : 'text-rose-700'}`}>{feedback?.message}</p>
        </form>
      )}
    </section>
  )
}
