import { PROGRESS_REWARDS } from '../rewards'
import type { AnswerFormat, BattleBoard, LobbyStudent, BattleDifficulty, BattleTopic, ClassInfo, Lang, Leaderboard, LeaderRow, StudentBattle } from './types'

// Classroom demo (no backend): a weekly table with demo classmates, and class battles in
// localStorage where demo classmates keep hitting the boss so the board feels alive.
// Same rules as backend/app/classroom.py: 10 damage per correct answer, a new problem after
// three misses, the boss is beaten once, a finished battle stays visible for an hour.

export interface MockStudent {
  id: number
  displayName: string
  classId?: number
  rewards?: string[]
  skins?: { key: string; equipped: boolean; type?: 'skin' | 'frame' | 'title' | 'helper' }[]
  /** Stars from the podiums of lesson mini-quizzes. */
  lessonStars?: number
}

export interface MockBattle {
  id: string
  classId: number
  topic: BattleTopic
  difficulty: BattleDifficulty
  maxHp: number
  status: 'active' | 'won' | 'stopped'
  startedAt: number
  finishedAt?: number
  /** Hits of this browser's students. */
  hits: { userId: number; name: string; at: number }[]
  tasks: Record<number, { id: string; prompt: Record<Lang, string>; answer: string; misses: number }>
}

export const BATTLE_DAMAGE = 10
export const BATTLE_HP = [300, 600, 1000]
/** Demo classmates deal a hit every few seconds. */
const DEMO_HIT_MS = 3500

const DEMO_CLASSMATES: Omit<LeaderRow, 'rank' | 'me'>[] = [
  { name: 'Аружан Б.', stars: 9, coins: 150, cleanWins: 2, skin: 'kalpak', frame: 'frame-gold', title: 'title-fair-hero' },
  { name: 'Ерасыл К.', stars: 6, coins: 110, cleanWins: 1, skin: 'racer-helmet', title: 'title-equations' },
  { name: 'Мадина С.', stars: 6, coins: 95, cleanWins: 2, skin: 'smart-glasses', frame: 'frame-space' },
  { name: 'Тимур А.', stars: 3, coins: 60, cleanWins: 0, title: 'title-explorer' },
  { name: 'Айлин Ж.', stars: 3, coins: 45, cleanWins: 1 },
  { name: 'Нурсултан Е.', stars: 0, coins: 25, cleanWins: 0 },
]
const DEMO_FIGHTERS = DEMO_CLASSMATES.map((c) => c.name)

export function shortName(displayName: string) {
  const [first, second] = displayName.trim().split(/\s+/)
  return second ? `${first} ${second[0]}.` : first || '?'
}

/** The skin, frame and title a demo student wears (same as the server sends). */
function worn(u: MockStudent): Pick<LeaderRow, 'skin' | 'frame' | 'title'> {
  const on = (type: 'skin' | 'frame' | 'title') => u.skins?.find((s) => s.equipped && (s.type ?? 'skin') === type)?.key ?? null
  return { skin: on('skin') as LeaderRow['skin'], frame: on('frame'), title: on('title') }
}

export function demoLeaderboard(students: MockStudent[], schoolClass: ClassInfo, meId: number | null): Leaderboard {
  const real = students
    .filter((u) => u.classId === schoolClass.id)
    .map((u) => ({
      name: shortName(u.displayName),
      stars: u.lessonStars ?? 0,
      coins: (u.rewards ?? []).reduce((sum, key) => sum + (PROGRESS_REWARDS[key] ?? 0), 0),
      cleanWins: 0,
      me: u.id === meId,
      ...worn(u),
    }))
  const all = [...DEMO_CLASSMATES.map((r) => ({ ...r, me: false })), ...real].sort(
    (a, b) => b.stars - a.stars || b.coins - a.coins || b.cleanWins - a.cleanWins || a.name.localeCompare(b.name),
  )
  let rank = 0
  let previous = ''
  const rows = all.map((r, i) => {
    const score = `${r.stars}/${r.coins}/${r.cleanWins}`
    if (score !== previous) [rank, previous] = [i + 1, score]
    return { ...r, rank }
  })
  const now = new Date()
  const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7))
  return {
    className: schoolClass.name,
    weekStart: monday.toISOString(),
    rows: [...rows.slice(0, 10), ...rows.slice(10).filter((r) => r.me)],
    classSize: rows.length,
  }
}

export const MOCK_BATTLE_COPY = {
  ru: {
    correct: `Попадание! −${BATTLE_DAMAGE} HP боссу.`,
    incorrect: 'Мимо! Проверь вычисления и попробуй ещё раз.',
    invalid: 'Запиши ответ числом или дробью, например 12 или 3/4.',
    swap: 'Мимо! Держи новую задачу — у тебя получится.',
  },
  kk: {
    correct: `Дәл тидің! Боссқа −${BATTLE_DAMAGE} HP.`,
    incorrect: 'Тимеді! Есебіңді тексеріп, қайта көр.',
    invalid: 'Жауапты санмен немесе бөлшекпен жаз, мысалы 12 немесе 3/4.',
    swap: 'Тимеді! Міне, жаңа есеп — сен міндетті түрде шешесің.',
  },
}

/** Every hit so far: this browser's students plus the demo classmates' steady stream. */
function allHits(battle: MockBattle) {
  const end = battle.finishedAt ?? Date.now()
  const demo = Array.from({ length: Math.max(0, Math.floor((end - battle.startedAt) / DEMO_HIT_MS)) }, (_, i) => ({
    userId: 0,
    name: DEMO_FIGHTERS[(i * 5) % DEMO_FIGHTERS.length],
    at: battle.startedAt + (i + 1) * DEMO_HIT_MS,
  }))
  return [...demo, ...battle.hits].sort((a, b) => a.at - b.at).slice(0, Math.ceil(battle.maxHp / BATTLE_DAMAGE))
}

/** Marks the boss beaten once the hits add up. */
export function settle(battle: MockBattle) {
  if (battle.status !== 'active') return
  const hits = allHits(battle)
  if (hits.length * BATTLE_DAMAGE >= battle.maxHp) Object.assign(battle, { status: 'won', finishedAt: hits[hits.length - 1].at })
}

export function latestBattle(battles: MockBattle[], classId: number) {
  const battle = [...battles].reverse().find((b) => b.classId === classId)
  if (!battle) return null
  settle(battle)
  return battle.status === 'active' || Date.now() - (battle.finishedAt ?? 0) < 3_600_000 ? battle : null
}

export function boardOf(schoolClass: ClassInfo, battle: MockBattle, present: LobbyStudent[] = []): BattleBoard {
  settle(battle)
  const hits = allHits(battle)
  const counts = new Map<string, number>()
  for (const h of hits) counts.set(h.name, (counts.get(h.name) ?? 0) + 1)
  return {
    id: battle.id,
    classId: battle.classId,
    className: schoolClass.name,
    classCode: schoolClass.code,
    topic: battle.topic,
    difficulty: battle.difficulty,
    maxHp: battle.maxHp,
    hp: Math.max(0, battle.maxHp - hits.length * BATTLE_DAMAGE),
    damagePerHit: BATTLE_DAMAGE,
    status: battle.status,
    hits: hits.length,
    fighters: counts.size,
    top: [...counts].sort((a, b) => b[1] - a[1]).slice(0, 5).map(([name, n]) => ({ name, hits: n })),
    recent: hits.slice(-6).reverse().map((h) => ({ name: h.name, at: new Date(h.at).toISOString() })),
    present,
    startedAt: new Date(battle.startedAt).toISOString(),
    finishedAt: battle.finishedAt ? new Date(battle.finishedAt).toISOString() : null,
  }
}

const pick = (low: number, high: number) => low + Math.floor(Math.random() * (high - low + 1))

const gcd = (a: number, b: number): number => (b ? gcd(b, a % b) : a)
const tenths = (n: number) => `${Math.floor(n / 10)},${n % 10}`

/** A server-like problem: prompt in both languages and the exact answer ("7", "3/4", "42/10"). */
export function mockProblem(topic: BattleTopic): { prompt: Record<Lang, string>; answer: string } {
  if (topic === 'equations') {
    const [a, x] = [pick(2, 9), pick(3, 12)]
    const eq = Math.random() < 0.5 ? `x + ${a} = ${x + a}` : `${a} · x = ${a * x}`
    return {
      answer: String(x),
      prompt: {
        ru: `Реши уравнение-загадку: ${eq}. Чему равен x? Запиши ответ целым числом.`,
        kk: `Теңдеу-жұмбақты шеш: ${eq}. x неге тең? Жауабыңды бүтін санмен жаз.`,
      },
    }
  }
  if (topic === 'gcd') {
    const base = pick(2, 6)
    const [a, b] = [base * pick(2, 6), base * pick(7, 9)]
    const lcm = (a * b) / gcd(a, b)
    return Math.random() < 0.5
      ? { answer: String(gcd(a, b)), prompt: { ru: `Найди наибольший общий делитель чисел ${a} и ${b}: НОД(${a}; ${b}).`, kk: `${a} және ${b} сандарының ең үлкен ортақ бөлгішін тап: ЕҮОБ(${a}; ${b}).` } }
      : { answer: String(lcm), prompt: { ru: `Найди наименьшее общее кратное чисел ${a} и ${b}: НОК(${a}; ${b}).`, kk: `${a} және ${b} сандарының ең кіші ортақ еселігін тап: ЕКОЕ(${a}; ${b}).` } }
  }
  if (topic === 'decimals') {
    const [a, b] = [pick(15, 59), pick(11, 39)]
    const expr = `${tenths(a)} + ${tenths(b)}`
    return { answer: `${a + b}/10`, prompt: { ru: `Вычисли: ${expr}. Запиши ответ десятичной дробью, например 4,2.`, kk: `Есепте: ${expr}. Жауапты ондық бөлшекпен жаз, мысалы 4,2.` } }
  }
  if (topic === 'parts') {
    const [left, right] = [[1, 2], [2, 3], [3, 5], [1, 3]][pick(0, 3)]
    const total = (left + right) * pick(3, 8)
    return {
      answer: String((total / (left + right)) * right),
      prompt: {
        ru: `Ленту длиной ${total} см разрезали на две части в отношении ${left} : ${right}. Какова длина большей части в сантиметрах?`,
        kk: `Ұзындығы ${total} см таспаны ${left} : ${right} қатынасында екі бөлікке кесті. Үлкен бөліктің ұзындығы неше сантиметр?`,
      },
    }
  }
  if (topic === 'addfractions') {
    const d = [5, 7, 8, 9, 12][pick(0, 4)]
    const [x, y] = [pick(1, d - 1), pick(1, d - 1)]
    const [hi, lo] = x >= y ? [x, y] : [y, x]
    const sum = Math.random() < 0.5 || hi === lo
    const expr = sum ? `${x}/${d} + ${y}/${d}` : `${hi}/${d} − ${lo}/${d}`
    return {
      answer: `${sum ? x + y : hi - lo}/${d}`,
      prompt: {
        ru: `Вычисли: ${expr}. Запиши ответ дробью (например 5/8) или смешанным числом (например 1 1/2).`,
        kk: `Есепте: ${expr}. Жауапты бөлшекпен (мысалы 5/8) немесе аралас санмен (мысалы 1 1/2) жаз.`,
      },
    }
  }
  if (topic === 'negatives') {
    const a = -pick(2, 20)
    const b = pick(2, 20) * (Math.random() < 0.5 ? 1 : -1)
    const sum = Math.random() < 0.5
    const show = (n: number) => (n < 0 ? `(−${-n})` : String(n))
    const expr = `−${-a} ${sum ? '+' : '−'} ${show(b)}`
    return { answer: String(sum ? a + b : a - b), prompt: { ru: `Вычисли: ${expr}. Не забудь про знак ответа.`, kk: `Есепте: ${expr}. Жауаптың таңбасын ұмытпа.` } }
  }
  if (topic === 'linear') {
    const [a, x, b] = [pick(2, 9), pick(-9, 12) || 4, pick(1, 20) * (Math.random() < 0.5 ? 1 : -1)]
    const right = a * x + b
    const eq = `${a}x ${b > 0 ? '+' : '−'} ${Math.abs(b)} = ${right < 0 ? `−${-right}` : right}`
    return { answer: String(x), prompt: { ru: `Реши уравнение: ${eq}. Чему равен x?`, kk: `Теңдеуді шеш: ${eq}. x неге тең?` } }
  }
  if (topic === 'jointwork') {
    const [a, b] = [[3, 6], [4, 12], [6, 12], [10, 15], [6, 3]][pick(0, 4)]
    return {
      answer: String((a * b) / (a + b)),
      prompt: {
        ru: `Пифик расставит книги в школьной библиотеке за ${a} ч, а робот Шестерёнка — за ${b} ч. За сколько часов они расставят все книги, если будут работать вместе? Ответ запиши числом, дробью или смешанным числом (например 2 2/5).`,
        kk: `Пифик мектеп кітапханасындағы кітаптарды ${a} сағатта, ал Тетік робот ${b} сағатта орналастырады. Бірге жұмыс істесе, барлық кітапты неше сағатта орналастырады? Жауапты санмен, бөлшекпен немесе аралас санмен жаз (мысалы 2 2/5).`,
      },
    }
  }
  if (topic === 'fractionof') {
    const [n, d] = [pick(1, 4), [5, 6, 8][pick(0, 2)]]
    const total = d * pick(5, 30)
    return {
      answer: String((total / d) * (d - n)),
      prompt: {
        ru: `Семья Аруны едет в Бурабай, весь путь — ${total} км. Они уже проехали ${n}/${d} пути. Сколько километров им осталось проехать? Ответ запиши целым числом.`,
        kk: `Аруна отбасы Бурабайға бара жатыр, бүкіл жол — ${total} км. Олар жолдың ${n}/${d} бөлігін жүріп өтті. Тағы неше километр жүру керек? Жауапты бүтін санмен жаз.`,
      },
    }
  }
  if (topic === 'fractionstory') {
    const d = pick(6, 12)
    const [a, b] = [pick(1, Math.floor(d / 2)), pick(1, Math.floor(d / 2) - 1)]
    return {
      answer: `${a + b}/${d}`,
      prompt: {
        ru: `Аруна в первый день прочитала ${a}/${d} книги, во второй — ${b}/${d} книги. Какую часть книги она прочитала за два дня? Ответ запиши числом, дробью или смешанным числом (например 2 2/5).`,
        kk: `Аруна бірінші күні кітаптың ${a}/${d} бөлігін, екінші күні ${b}/${d} бөлігін оқыды. Екі күнде кітаптың қандай бөлігін оқыды? Жауапты санмен, бөлшекпен немесе аралас санмен жаз (мысалы 2 2/5).`,
      },
    }
  }
  if (topic === 'decimalstory') {
    const [price, kg] = [pick(30, 90) * 10, pick(11, 49)]
    return {
      answer: `${price * kg}/10`,
      prompt: {
        ru: `На ярмарке 1 кг апорта стоит ${price} тг. Сколько тенге стоят ${tenths(kg)} кг? Ответ запиши числом, например 12,5.`,
        kk: `Жәрмеңкеде 1 кг апорт ${price} теңге тұрады. ${tenths(kg)} кг апорт неше теңге тұрады? Жауапты санмен жаз, мысалы 12,5.`,
      },
    }
  }
  if (topic === 'decimalops') {
    const [a, b] = [pick(11, 99), pick(2, 9)]
    return { answer: `${a * b}/10`, prompt: { ru: `Вычисли: ${tenths(a)} · ${b}. Запиши ответ десятичной дробью, например 4,2.`, kk: `Есепте: ${tenths(a)} · ${b}. Жауапты ондық бөлшекпен жаз, мысалы 4,2.` } }
  }
  const [pizzas, friends] = [pick(1, 3), pick(4, 7)]
  return {
    answer: `${pizzas}/${friends}`,
    prompt: {
      ru: `Пиццы: ${pizzas}. Их делят поровну на ${friends} друзей. Какую долю пиццы получит каждый? Запиши ответ дробью.`,
      kk: `Пицца саны: ${pizzas}. Оны ${friends} дос тең бөледі. Әрқайсысы пиццаның қандай үлесін алады? Жауабыңды бөлшекпен жаз.`,
    },
  }
}

export const answerFormatOf = (topic: BattleTopic): AnswerFormat =>
  topic === 'fractions' || topic === 'addfractions' || topic === 'jointwork' || topic === 'fractionstory' ? 'fraction'
    : topic === 'decimals' || topic === 'decimalops' || topic === 'decimalstory' ? 'decimal'
      : topic === 'negatives' || topic === 'linear' ? 'signed' : 'whole-number'

function mockTask(topic: BattleTopic): MockBattle['tasks'][number] {
  return { id: `task-${Date.now()}-${pick(0, 9999)}`, misses: 0, ...mockProblem(topic) }
}

export function checkMockAnswer(answer: string, expected: string): 'correct' | 'incorrect' | 'invalid' {
  const raw = answer.trim().replace(/^x\s*=\s*/i, '').replace(/[−–]/g, '-')
  const sign = raw.startsWith('-') ? -1 : 1
  const value = raw.replace(/^[+-]/, '')
  const [en, ed] = expected.includes('/') ? expected.split('/').map(Number) : [Number(expected), 1]
  const mixed = /^(\d+)\s+(\d+)\s*\/\s*(\d+)$/.exec(value)
  const fraction = /^(\d+)\s*\/\s*(\d+)$/.exec(value)
  const decimal = /^(\d+)(?:[.,](\d+))?$/.exec(value)
  let n: number
  let d: number
  if (mixed) [n, d] = [Number(mixed[1]) * Number(mixed[3]) + Number(mixed[2]), Number(mixed[3])]
  else if (fraction) [n, d] = [Number(fraction[1]), Number(fraction[2])]
  else if (decimal) [n, d] = [Number(decimal[1] + (decimal[2] ?? '')), 10 ** (decimal[2]?.length ?? 0)]
  else return 'invalid'
  n *= sign
  return d === 0 ? 'invalid' : n * ed === en * d ? 'correct' : 'incorrect'
}

export function studentView(battle: MockBattle, userId: number, lang: Lang): StudentBattle {
  settle(battle)
  const hits = allHits(battle)
  let task: StudentBattle['task'] = null
  if (battle.status === 'active') {
    const open = (battle.tasks[userId] ??= mockTask(battle.topic))
    task = { id: open.id, prompt: open.prompt[lang], answerFormat: answerFormatOf(battle.topic) }
  }
  return {
    id: battle.id,
    topic: battle.topic,
    maxHp: battle.maxHp,
    hp: Math.max(0, battle.maxHp - hits.length * BATTLE_DAMAGE),
    damagePerHit: BATTLE_DAMAGE,
    status: battle.status,
    myHits: battle.hits.filter((h) => h.userId === userId).length,
    classHits: hits.length,
    task,
  }
}

// ---- solo review drill (demo) --------------------------------------------------------------

const PRACTICE_LENGTH = 5
type MockLevel = 'A' | 'B' | 'C'
const STEPPED_TOPICS: readonly BattleTopic[] = ['addfractions', 'negatives', 'linear', 'decimalops', 'jointwork', 'fractionof', 'fractionstory', 'decimalstory']
const LEVELS: readonly MockLevel[] = ['A', 'B', 'C']
interface MockPracticeTask {
  topic: BattleTopic
  number: number
  prompt: Record<Lang, string>
  answer: string
  level: MockLevel | null
  misses: number
  /** A review run: the items it goes through, in order. */
  review?: string[]
  reviewTopics?: { topic: BattleTopic; level: MockLevel | null }[]
}
const practiceTasks = new Map<string, MockPracticeTask>()

export const isSteppedTopic = (topic: BattleTopic) => STEPPED_TOPICS.includes(topic)

function practiceView(id: string, task: MockPracticeTask, lang: Lang) {
  return {
    id, topic: task.topic, prompt: task.prompt[lang], answerFormat: answerFormatOf(task.topic), number: task.number,
    total: task.review ? task.review.length : PRACTICE_LENGTH, level: task.level, review: !!task.review,
  }
}

export function mockPracticeTask(
  topic: BattleTopic, number: number, lang: Lang, level?: MockLevel | null,
  review?: { items: string[]; topics: { topic: BattleTopic; level: MockLevel | null }[] },
) {
  const id = `practice-${Date.now()}-${pick(0, 9999)}`
  const problem = mockProblem(topic)
  const task: MockPracticeTask = {
    topic, number, ...problem, misses: 0,
    level: isSteppedTopic(topic) ? (level ?? 'A') : null,
    review: review?.items, reviewTopics: review?.topics,
  }
  practiceTasks.set(id, task)
  return practiceView(id, task, lang)
}

/** The topic of a demo drill task (before it is answered). */
export const mockPracticeTopic = (taskId: string) => practiceTasks.get(taskId)?.topic

function nextLevel(level: MockLevel | null, misses: number, revealed: boolean): MockLevel | null {
  if (!level) return null
  const i = LEVELS.indexOf(level)
  if (revealed) return LEVELS[Math.max(0, i - 1)]
  return misses === 0 ? LEVELS[Math.min(2, i + 1)] : level
}

/** What closed: for the account mock to log mastery and schedule a review. */
export interface ClosedPractice { topic: BattleTopic; level: MockLevel | null; misses: number; revealed: boolean; reviewItem?: string }

export function mockPracticeAnswer(taskId: string, answer: string, lang: Lang) {
  const task = practiceTasks.get(taskId)
  if (!task) return null
  const status = checkMockAnswer(answer, task.answer)
  const copy = MOCK_PRACTICE_COPY[lang]
  const total = task.review ? task.review.length : PRACTICE_LENGTH
  if (status === 'invalid') return { result: { status, message: copy.invalid, solved: task.number - 1, total, next: practiceView(taskId, task, lang) } }
  const revealed = status === 'incorrect' && ++task.misses >= 2
  if (status === 'incorrect' && !revealed) {
    return { result: { status, message: copy.hint, solved: task.number - 1, total, next: practiceView(taskId, task, lang), steps: copy.hintSteps } }
  }
  practiceTasks.delete(taskId)
  const closed: ClosedPractice = { topic: task.topic, level: task.level, misses: task.misses, revealed, reviewItem: task.review?.[task.number - 1] }
  let next = null
  if (task.review) {
    const following = task.reviewTopics?.[task.number]
    if (following) next = mockPracticeTask(following.topic, task.number + 1, lang, following.level, { items: task.review, topics: task.reviewTopics! })
  } else if (task.number < PRACTICE_LENGTH) {
    next = mockPracticeTask(task.topic, task.number + 1, lang, nextLevel(task.level, task.misses, revealed))
  }
  const message = revealed ? (next ? copy.revealed : copy.revealedDone) : next ? copy.correct : copy.done
  const steps = revealed ? [...copy.hintSteps, copy.answerIs(task.answer)] : undefined
  return { result: { status, message, solved: task.number, total, next, steps, revealed }, closed }
}

const MOCK_PRACTICE_COPY = {
  ru: {
    correct: 'Верно! Следующая задача.', done: 'Верно! Тренировка пройдена — тема закреплена.',
    incorrect: 'Пока неверно. Проверь вычисления и попробуй ещё раз.', invalid: 'Запиши ответ числом или дробью, например 12, 3/4 или 4,2.',
    hint: 'Пока неверно. Вот как решать — допиши ответ сам:', revealed: 'Разберём решение. Дальше — новая задача.', revealedDone: 'Разберём решение. Тренировка пройдена.',
    hintSteps: ['Выпиши, что известно и что нужно найти.', 'Составь действие (или уравнение) по условию.', 'Посчитай и проверь, подходит ли ответ к вопросу.'],
    answerIs: (a: string) => `Ответ: ${a}.`,
  },
  kk: {
    correct: 'Дұрыс! Келесі есеп.', done: 'Дұрыс! Жаттығу аяқталды — тақырып бекітілді.',
    incorrect: 'Әзірге дұрыс емес. Есебіңді тексеріп, қайта көр.', invalid: 'Жауапты санмен немесе бөлшекпен жаз, мысалы 12, 3/4 немесе 4,2.',
    hint: 'Әзірге дұрыс емес. Былай шешеміз — жауабын өзің жаз:', revealed: 'Шешімін талдайық. Әрі қарай — жаңа есеп.', revealedDone: 'Шешімін талдайық. Жаттығу аяқталды.',
    hintSteps: ['Не белгілі екенін және не табу керегін жаз.', 'Шарт бойынша амалды (немесе теңдеуді) құр.', 'Есепте де, жауап сұраққа сай ма — тексер.'],
    answerIs: (a: string) => `Жауабы: ${a}.`,
  },
}

/** Demo classmates in a board's lobby (they cannot be removed). */
export const DEMO_LOBBY: LobbyStudent[] = DEMO_FIGHTERS.map((name, i) => ({ id: -(i + 1), name }))
