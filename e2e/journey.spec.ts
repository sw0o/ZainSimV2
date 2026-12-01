import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

const bank = JSON.parse(readFileSync(join(__dirname, '../content/bank/trial1.json'), 'utf8'))
const SHOT = join(__dirname, 'screenshots')
const shot = (p: Page, n: string) => p.screenshot({ path: join(SHOT, n + '.png') })
const errors: string[] = []
const watch = (p: Page) => { p.on('console', (m) => { if (m.type() === 'error' && !/401|Failed to load resource/.test(m.text())) errors.push(m.text()) }); p.on('pageerror', (e) => errors.push('page: ' + e.message)) }
async function register(p: Page, name: string) {
  await p.goto('/')
  await p.getByRole('radio', { name: 'Create account' }).click()
  await p.getByLabel('Username').fill(name); await p.getByLabel('Display name').fill('Test Learner'); await p.getByLabel(/Password/).fill('e2e-generated-pass')
  await p.getByRole('button', { name: 'Create account', exact: true }).click()
  // A new account sees the guided tour once (covered in tour.spec.ts); close it here.
  await expect(p.getByRole('dialog', { name: 'Welcome to ZainSim' })).toBeVisible()
  await p.getByRole('button', { name: 'Skip tour' }).click()
  await expect(p.getByRole('dialog')).toHaveCount(0)
  await expect(p.getByRole('heading', { name: /^Welcome,/ })).toBeVisible()
}
/** Every device must be drawn fully inside its topology panel and be readable. */
async function inside(panel: any) {
  const b = (await panel.boundingBox())!, nodes = await panel.locator('.react-flow__node-dev').all()
  expect(nodes.length).toBeGreaterThan(0)
  for (const n of nodes) { const r = (await n.boundingBox())!; expect(r.x).toBeGreaterThanOrEqual(b.x); expect(r.y).toBeGreaterThanOrEqual(b.y); expect(r.x + r.width).toBeLessThanOrEqual(b.x + b.width); expect(r.y + r.height).toBeLessThanOrEqual(b.y + b.height); expect(r.width).toBeGreaterThan(45) }
}
const saved = (p: Page) => expect(p.getByTestId('save-state')).toHaveText('Saved')
/** Wait for entrance animations to end, so measured positions (drags, port spots) do not move. */
const still = (p: Page) => p.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().endTime === Infinity))
async function goto(p: Page, n: number) { await p.getByRole('button', { name: 'Questions' }).click(); await p.getByRole('button', { name: new RegExp(`^Question ${n},`) }).click(); await expect(p.getByText(`Question ${n} of 120`, { exact: true })).toBeVisible(); await still(p) }
async function term(p: Page, dev: string, lines: string[]) {
  await p.getByRole('tab', { name: dev, exact: true }).click()
  await p.waitForTimeout(250)
  for (const l of lines) { const done = p.waitForResponse((r) => r.url().endsWith('/exec')); await p.keyboard.type(l); await p.keyboard.press('Enter'); await done; await p.waitForTimeout(40) }
}
/** Options long enough that clicking them by exact text cannot hit another element. */
const plain = (q: any) => q.body.options.every((o: any) => o.text.length > 3)
/** Forms are ordered per attempt, so find the first task of a type (and filter) in the open attempt. */
async function find(p: Page, ty: string, f = (_: any) => true): Promise<[number, any]> {
  const id = p.url().match(/\/attempt\/(\d+)/)![1]
  const items = (await (await p.request.get(`/api/attempts/${id}`)).json()).items
  for (const it of items.filter((x: any) => x.type === ty)) {
    await goto(p, it.pos); const code = await p.locator('[data-code]').first().getAttribute('data-code'), q = bank.find((b: any) => b.id === code)
    if (q && f(q)) return [it.pos, q]
  }
  throw new Error(`no ${ty} task in this attempt`)
}
const opt = (q: any, id: string) => q.body.options.find((o: any) => o.id === id).text.replace(/[`*]/g, '')

test('full journey: registration to results', async ({ page: p }) => {
  watch(p)
  await p.goto('/'); await p.waitForTimeout(700); await shot(p, '01-login')
  await register(p, 'learner1'); await shot(p, '02-dashboard-empty')
  await p.getByRole('link', { name: 'Assessments' }).click()
  await expect(p.getByRole('heading', { name: 'Trial 3' })).toBeVisible(); await shot(p, '03-assessments')
  await p.getByRole('button', { name: 'Exam Mode' }).first().click(); await shot(p, '04-start-exam')
  await p.getByRole('button', { name: 'Start exam' }).click()
  await expect(p.getByRole('timer')).toContainText('3:59:')
  await expect(p.getByRole('button', { name: 'Hint' })).toHaveCount(0)

  // single answer, with flag, confidence and a change of mind
  let [n, q] = await find(p, 'single', plain)
  await p.getByText(opt(q, q.body.options.find((o: any) => !q.key.correct.includes(o.id)).id), { exact: true }).click()
  await p.getByText(opt(q, q.key.correct[0]), { exact: true }).click()
  await p.getByRole('radio', { name: 'Confidence 4 of 5' }).click(); await p.getByRole('button', { name: 'Flag' }).click(); await p.getByRole('button', { name: 'Not sure' }).click()
  await saved(p); await shot(p, '05-single')
  const singlePos = n
  // multiple answers
  ;[n, q] = await find(p, 'multi')
  for (const c of q.key.correct) await p.getByText(opt(q, c), { exact: true }).click()
  await saved(p); await shot(p, '06-multi')
  // dropdown
  ;[n, q] = await find(p, 'dropdown')
  for (const [k, v] of Object.entries(q.key.blanks)) await p.getByLabel(`Blank ${k}`, { exact: true }).selectOption(v as string)
  await saved(p); await shot(p, '07-dropdown')
  // matching by dragging with the mouse
  ;[n, q] = await find(p, 'dnd', (x) => x.body.mode === 'match')
  for (const [i, t] of Object.entries(q.key.map)) {
    const it = q.body.items.find((x: any) => x.id === i).text, ta = q.body.targets.find((x: any) => x.id === t).text
    const a = (await p.getByRole('button', { name: it, exact: true }).boundingBox())!, b = (await p.getByRole('group', { name: `Target ${ta}`, exact: true }).boundingBox())!
    await p.mouse.move(a.x + a.width / 2, a.y + a.height / 2); await p.mouse.down(); await p.mouse.move(a.x + a.width / 2 + 12, a.y + a.height / 2, { steps: 3 }); await p.mouse.move(b.x + b.width / 2, b.y + b.height / 2, { steps: 12 }); await p.mouse.up()
  }
  await expect(p.getByText('Every item is placed.')).toBeVisible(); await saved(p); await shot(p, '08-dnd-match')
  // ordering with buttons
  ;[n, q] = await find(p, 'dnd', (x) => x.body.mode === 'order')
  const want = q.key.order.map((i: string) => q.body.items.find((x: any) => x.id === i).text)
  await p.getByRole('button', { name: 'Use this order as my answer' }).click()
  for (let k = 0; k < want.length; k++) for (let guard = 0; guard < 12; guard++) {
    const rows = await p.locator('ol > li').allInnerTexts(); const at = rows.findIndex((r) => r.includes(want[k])); if (at <= k) break
    await p.getByRole('button', { name: `Move ${want[k]} up` }).click()
  }
  await saved(p); await shot(p, '09-dnd-order')
  // labels on a topology: select a role, then the port
  ;[n, q] = await find(p, 'dnd', (x) => x.body.spots)
  for (const [i, t] of Object.entries(q.key.map)) { const lab = q.body.targets.find((x: any) => x.id === t).text, sp = q.body.items.find((x: any) => x.id === i).text; const chip = p.getByRole('button', { name: lab, exact: true }); if ((await chip.getAttribute('aria-pressed')) !== 'true') await chip.click(); await p.getByRole('button', { name: new RegExp(`^Port ${sp}: `) }).click() }
  await saved(p); await shot(p, '10-dnd-label')
  // exhibit with enlargement
  ;[n, q] = await find(p, 'exhibit', (x) => x.exhibits.some((e: any) => e.kind === 'topology'))
  for (const c of q.key.correct) await p.getByText(opt(q, c), { exact: true }).click()
  await saved(p); await p.waitForTimeout(600); await inside(p.locator('.react-flow').first()); await shot(p, '11-exhibit'); await p.getByRole('button', { name: /Enlarge/ }).first().click(); await p.waitForTimeout(800); await shot(p, '12-exhibit-large'); await inside(p.locator('dialog[open] .react-flow')); await p.keyboard.press('Escape')
  // configuration, troubleshooting and full lab through the terminal
  let labPos = 0
  for (const ty of ['config', 'troubleshoot', 'lab']) {
    ;[n, q] = await find(p, ty); if (ty === 'lab') labPos = n
    await expect(p.getByTestId('terminal')).toBeVisible()
    await p.waitForTimeout(600); await inside(p.locator('.react-flow'))
    if (ty === 'troubleshoot') { await shot(p, '13-troubleshoot-start'); await p.getByText(q.body.causes.find((c: any) => c.id === q.key.cause).text.replace(/`/g, ''), { exact: true }).click(); await p.getByLabel('Explain the fault').fill('Found in the trunk output.') }
    for (const [dev, lines] of q.key.reference) {
      const kind = q.key.topology.devices[dev].kind, pre = kind === 'pc' ? [] : /^(show|ping|trace|clear)/.test(lines[0]) ? ['end', 'enable'] : ['end', 'enable', 'configure terminal']
      await term(p, dev, [...pre, ...lines])
    }
    if (ty === 'lab') for (const f of q.body.doc_fields) await p.getByLabel(f.label).fill(q.key.doc[f.id][0])
    await saved(p); await p.waitForTimeout(400); await shot(p, '14-' + ty)
  }
  // reload keeps everything
  await p.reload(); await goto(p, singlePos)
  await expect(p.getByRole('radio', { name: 'Confidence 4 of 5' })).toHaveAttribute('aria-checked', 'true')
  await expect(p.locator('input[type=radio]:checked')).toHaveCount(1)
  await p.getByRole('button', { name: 'Questions' }).click(); await shot(p, '15-navigator'); await p.keyboard.press('Escape')
  await p.getByRole('button', { name: 'Submit', exact: true }).click(); await shot(p, '16-submit')
  await p.getByRole('button', { name: 'Submit attempt' }).click()
  await expect(p.getByRole('heading', { name: 'Trial 1 results' })).toBeVisible()
  await expect(p.getByText('10/120')).toBeVisible()
  await p.waitForTimeout(900); await shot(p, '17-results'); await p.screenshot({ path: join(SHOT, '18-results-full.png'), fullPage: true })
  await p.goto(p.url().replace('/results/', '/review/') + '/' + singlePos)
  await expect(p.getByText('Interaction timeline')).toBeVisible()
  for (const t of ['First answer', 'Answer changed', 'Flagged', 'Marked Not Sure', 'Answer submitted']) await expect(p.getByText(t, { exact: true }).first()).toBeVisible()
  await shot(p, '19-review'); await p.getByRole('button', { name: 'Replay' }).click(); await p.waitForTimeout(1200); await shot(p, '20-replay')
  await p.goto(p.url().replace(/\d+$/, String(labPos))); await expect(p.getByText('Validation evidence')).toBeVisible(); await shot(p, '21-review-lab')
  for (const [u, name] of [['/', '22-dashboard'], ['/skills', '23-skills'], ['/benchmarks', '24-benchmarks'], ['/labs', '25-labs'], ['/settings', '26-settings']] as const) { await p.goto(u); await p.waitForTimeout(900); await shot(p, name) }
  expect(errors).toEqual([])
})

test('try mode: hint, check, pause, resume, retest and sign in again', async ({ page: p }) => {
  watch(p); await register(p, 'learner2')
  await p.getByRole('link', { name: 'Assessments' }).click(); await p.getByRole('button', { name: 'Try Mode' }).nth(0).click(); await p.getByRole('button', { name: 'Start session' }).click()
  await expect(p.getByText('Question 1 of 120', { exact: true })).toBeVisible()
  const [n, q] = await find(p, 'single', plain)
  await p.getByRole('button', { name: 'Hint' }).click(); await expect(p.getByText('Assisted')).toBeVisible()
  await p.getByText(opt(q, q.key.correct[0]), { exact: true }).click(); await p.getByRole('button', { name: 'Check' }).click(); await expect(p.getByText('Correct.', { exact: true })).toBeVisible(); await shot(p, '30-try-check')
  await p.getByRole('button', { name: 'Pause' }).click(); await expect(p.getByRole('heading', { name: 'Paused' })).toBeVisible(); await shot(p, '31-paused')
  await p.getByRole('button', { name: 'Resume' }).click(); await expect(p.getByText(`Question ${n} of 120`, { exact: true })).toBeVisible()
  await p.getByRole('button', { name: 'Submit', exact: true }).click(); await p.getByRole('button', { name: 'Submit attempt' }).click()
  await expect(p.getByText('does not count for independent mastery')).toBeVisible()
  await p.goto('/skills'); await p.getByLabel('Select VLSM for retest').check(); await p.getByRole('button', { name: /Retest 1 selected/ }).click(); await expect(p.getByText('Targeted retest')).toBeVisible()
  await p.goto('/'); await p.getByRole('button', { name: 'Sign out' }).click(); await expect(p.getByRole('heading', { name: 'Sign in' })).toBeVisible()
  await p.getByLabel('Username').fill('learner2'); await p.getByLabel(/Password/).fill('wrong'); await p.getByRole('button', { name: 'Sign in', exact: true }).click(); await expect(p.getByRole('alert')).toContainText('incorrect')
  await p.getByLabel(/Password/).fill('e2e-generated-pass'); await p.getByRole('button', { name: 'Sign in', exact: true }).click(); await expect(p.getByText('Targeted retest is in progress')).toBeVisible()
  expect(errors).toEqual([])
})

test('autosave survives a lost connection', async ({ page: p, context }) => {
  await register(p, 'learner3'); await p.getByRole('link', { name: 'Assessments' }).click(); await p.getByRole('button', { name: 'Try Mode' }).nth(0).click(); await p.getByRole('button', { name: 'Start session' }).click()
  await expect(p.getByText('Question 1 of 120', { exact: true })).toBeVisible(); const [n, q] = await find(p, 'single', plain)
  await context.setOffline(true); await p.getByText(opt(q, q.key.correct[0]), { exact: true }).click(); await expect(p.getByTestId('save-state')).toContainText('retrying')
  await context.setOffline(false); await saved(p); await p.reload(); await goto(p, n); await expect(p.locator('input[type=radio]:checked')).toHaveCount(1)
})

test('forward-only exam', async ({ page: p }) => {
  await register(p, 'learner4'); await p.getByRole('link', { name: 'Assessments' }).click(); await p.getByRole('button', { name: 'Exam Mode' }).nth(1).click(); await p.getByRole('radio', { name: 'Forward only' }).click(); await p.getByRole('button', { name: 'Start exam' }).click()
  await expect(p.getByRole('button', { name: 'Previous' })).toHaveCount(0)
  await p.getByRole('button', { name: 'Submit and continue' }).click(); await expect(p.getByText('Question 2 of 120', { exact: true })).toBeVisible()
  await p.getByRole('button', { name: 'Questions' }).click(); await expect(p.getByRole('button', { name: /^Question 1,/ })).toBeDisabled()
})

test('layout: themes, sizes, no horizontal overflow', async ({ page: p }) => {
  watch(p); await register(p, 'learner5')
  for (const [w, h] of [[1440, 900], [1024, 768], [768, 1024], [390, 844]]) { await p.setViewportSize({ width: w, height: h }); for (const u of ['/', '/assessments', '/skills', '/benchmarks', '/labs', '/settings']) { await p.goto(u); await p.waitForTimeout(350); const over = await p.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth); expect(over, `${u} at ${w}`).toBeLessThanOrEqual(0); if (w === 390 || w === 768) await shot(p, `40-${w}-${u.slice(1) || 'home'}`) } }
  await p.setViewportSize({ width: 1440, height: 900 }); await p.goto('/'); await p.getByRole('button', { name: 'Use light theme' }).click(); await p.goto('/assessments'); await p.waitForTimeout(400); await shot(p, '41-light-assessments')
  await p.getByRole('button', { name: 'Try Mode' }).nth(0).click(); await p.getByRole('button', { name: 'Start session' }).click(); await expect(p.getByText('Question 1 of 120', { exact: true })).toBeVisible()
  await find(p, 'lab'); await p.waitForTimeout(900); await shot(p, '42-light-lab')
  await find(p, 'exhibit'); await p.waitForTimeout(500); await shot(p, '43-light-exhibit')
  await p.setViewportSize({ width: 390, height: 844 }); await p.waitForTimeout(300); await shot(p, '44-mobile-exam')
  expect(errors).toEqual([])
})

test('certification simulation: mark, review screen, score report', async ({ page: p }) => {
  watch(p)
  await register(p, 'certsim1'); await p.getByRole('link', { name: 'Assessments' }).click()
  await p.getByRole('button', { name: 'Certification sim' }).first().click(); await shot(p, '50-cert-start')
  await p.getByRole('button', { name: 'Start exam' }).click()
  await expect(p.getByText('Question 1 of 120', { exact: true })).toBeVisible()
  await expect(p.getByText(/Certification simulation/)).toBeVisible()
  for (const name of ['Pause', 'Questions', 'Leave to assessments', 'Hint', 'Check']) await expect(p.getByRole('button', { name, exact: true })).toHaveCount(0)
  await expect(p.getByRole('radiogroup', { name: /Confidence/ })).toHaveCount(0)
  await p.getByRole('checkbox', { name: 'Mark for review' }).check(); await saved(p); await shot(p, '51-cert-item')
  const id = p.url().split('/').at(-1)
  expect((await p.request.post(`/api/attempts/${id}/q/120/open`, { headers: { 'X-ZainSim': '1' } })).ok()).toBeTruthy()
  p.on('dialog', (d) => d.accept())
  await p.reload(); await expect(p.getByText('Question 120 of 120', { exact: true })).toBeVisible()
  await p.locator('footer').getByRole('button', { name: 'Review screen' }).click()
  await expect(p.getByTestId('review-screen')).toBeVisible(); await expect(p.getByText('1 marked for review')).toBeVisible(); await shot(p, '52-cert-review')
  await p.getByRole('button', { name: 'Review marked (1)' }).click()
  await expect(p.getByText('Question 1 of 120', { exact: true })).toBeVisible(); await expect(p.getByText('Reviewing 1 of 1')).toBeVisible()
  await p.locator('footer').getByRole('button', { name: 'Review screen' }).click()
  await p.getByRole('button', { name: 'End review' }).click(); await p.getByRole('button', { name: 'End exam' }).click()
  await expect(p.getByTestId('score-report')).toBeVisible(); await expect(p.getByTestId('grade')).toHaveText('FAIL')
  await p.waitForTimeout(500); await shot(p, '53-cert-report')
  expect(errors).toEqual([])
})
