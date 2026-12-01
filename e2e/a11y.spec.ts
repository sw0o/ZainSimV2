import AxeBuilder from '@axe-core/playwright'
import { expect, test, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

/** Accessibility: axe on every screen in both themes, and the main tasks done with the keyboard only. */
const bank = JSON.parse(readFileSync(join(__dirname, '../content/bank/trial1.json'), 'utf8'))
const focused = (p: Page) => p.evaluate(() => { const a = document.activeElement!; return `${a.tagName}#${a.id} ${a.getAttribute('role') ?? ''} ${a.getAttribute('aria-label') ?? ''} ${(a.textContent ?? '').slice(0, 60)}` })
const said = (p: Page) => p.getByTestId('announce-polite')
async function register(p: Page, name: string) {
  await p.goto('/'); await p.getByRole('radio', { name: 'Create account' }).click()
  await p.getByLabel('Username').fill(name); await p.getByLabel('Display name').fill('Keyboard User'); await p.getByLabel(/Password/).fill('e2e-generated-pass')
  await p.getByRole('button', { name: 'Create account', exact: true }).click()
  // A new account sees the guided tour once; close it with the keyboard.
  await expect(p.getByRole('dialog', { name: 'Welcome to ZainSim' })).toBeVisible(); await p.keyboard.press('Escape'); await expect(p.getByRole('dialog')).toHaveCount(0)
  await expect(p.getByRole('heading', { name: /^Welcome,/ })).toBeVisible()
}
async function goto(p: Page, n: number) { await p.getByRole('button', { name: 'Questions' }).click(); await p.getByRole('button', { name: new RegExp(`^Question ${n},`) }).click(); await expect(p.getByText(`Question ${n} of 120`, { exact: true })).toBeVisible(); await p.waitForTimeout(500) }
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
/** Wait for entrance animations to end: contrast measured mid-fade is not what the learner reads. */
const still = (p: Page) => p.waitForFunction(() => document.getAnimations().every((a) => a.playState !== 'running' || a.effect?.getComputedTiming().endTime === Infinity))
async function axe(p: Page, where: string, found: string[]) {
  for (const theme of ['dark', 'light']) {
    await p.evaluate((t) => { if (t === 'light') document.documentElement.dataset.theme = 'light'; else delete document.documentElement.dataset.theme }, theme)
    await p.waitForTimeout(150); await still(p)
    const r = await new AxeBuilder({ page: p }).withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa']).analyze()
    for (const v of r.violations) for (const n of v.nodes) found.push(`${where} (${theme}) ${v.id}: ${n.target.join(' ')}`)
  }
}

test('axe finds no WCAG A/AA violations on any screen, in either theme', async ({ page: p }) => {
  const found: string[] = []
  await p.goto('/'); await p.waitForTimeout(500); await axe(p, 'sign-in', found)
  await register(p, 'axe1')
  for (const u of ['/', '/assessments', '/study', '/report', '/skills', '/benchmarks', '/labs', '/settings']) { await p.goto(u); await p.waitForTimeout(900); await axe(p, u, found) }
  await p.getByRole('button', { name: 'Replay the tour' }).click(); await expect(p.getByRole('dialog', { name: 'Welcome to ZainSim' })).toBeVisible(); await p.waitForTimeout(500); await axe(p, 'tour', found); await p.keyboard.press('Escape')
  await p.goto('/assessments'); await p.getByRole('button', { name: 'Try Mode' }).nth(0).click(); await axe(p, 'start dialog', found)
  await p.getByRole('button', { name: 'Start session' }).click(); await expect(p.getByText('Question 1 of 120', { exact: true })).toBeVisible()
  await p.getByRole('button', { name: 'Questions' }).click(); await p.waitForTimeout(300); await axe(p, 'navigator', found); await p.keyboard.press('Escape')
  const kinds: [string, string, (x: any) => boolean][] = [['single', 'single', () => true], ['multi', 'multi', () => true], ['dropdown', 'dropdown', () => true], ['match', 'dnd', (x) => x.body.mode === 'match'], ['order', 'dnd', (x) => x.body.mode === 'order'], ['label', 'dnd', (x) => !!x.body.spots], ['exhibit', 'exhibit', () => true], ['config', 'config', () => true], ['troubleshoot', 'troubleshoot', () => true], ['lab', 'lab', () => true]]
  for (const [name, ty, f] of kinds) { await find(p, ty, f); await axe(p, name, found) }
  await p.getByRole('button', { name: 'Submit', exact: true }).click(); await p.getByRole('button', { name: 'Submit attempt' }).click(); await expect(p.getByRole('heading', { name: /results/ })).toBeVisible(); await p.waitForTimeout(900); await axe(p, 'results', found)
  await p.goto(p.url().replace('/results/', '/review/') + '/1'); await p.waitForTimeout(900); await axe(p, 'review', found)
  expect(found).toEqual([])
})

test('keyboard only: navigation, answering, drag and drop, lab console', async ({ page: p }) => {
  await register(p, 'keys1')
  await p.keyboard.press('Tab'); expect(await focused(p)).toContain('Skip to content')
  await p.getByRole('link', { name: 'Assessments' }).focus(); await p.keyboard.press('Enter')
  await expect.poll(() => focused(p)).toMatch(/^H1/)
  await expect(p).toHaveTitle('Assessments · ZainSim')
  await p.getByRole('button', { name: 'Try Mode' }).nth(0).focus(); await p.keyboard.press('Enter'); await p.getByRole('button', { name: 'Start session' }).focus(); await p.keyboard.press('Enter')
  await expect(p.getByText('Question 1 of 120', { exact: true })).toBeVisible()
  await expect.poll(() => focused(p)).toMatch(/^H1#qstem/); await expect(said(p)).toContainText('1 of 120')

  // Alt+N, then confidence with arrows
  await p.keyboard.press('Alt+KeyN'); await expect(p.getByText('Question 2 of 120', { exact: true })).toBeVisible(); await expect.poll(() => focused(p)).toMatch(/^H1#qstem/)
  await p.getByRole('radio', { name: 'Confidence 1 of 5' }).focus(); await p.keyboard.press('ArrowRight')
  await expect(p.getByRole('radio', { name: 'Confidence 2 of 5' })).toHaveAttribute('aria-checked', 'true'); await expect(p.getByRole('radio', { name: 'Confidence 2 of 5' })).toBeFocused()

  // single answer: Tab from the stem, arrows choose; Check result is announced
  await find(p, 'single'); await p.keyboard.press('Tab'); await p.keyboard.press('Space')
  await expect(p.locator('input[type=radio]:checked')).toHaveCount(1)
  await p.getByRole('button', { name: 'Check' }).click(); await expect(said(p)).toContainText(/correct/i)

  // matching: Enter selects, Place here places, focus follows the item
  let [, q] = await find(p, 'dnd', (x) => x.body.mode === 'match')
  for (const [i, t] of Object.entries(q.key.map)) {
    const it = q.body.items.find((x: any) => x.id === i).text, ta = q.body.targets.find((x: any) => x.id === t).text
    await p.getByRole('button', { name: it, exact: true }).focus(); await p.keyboard.press('Enter')
    await expect(p.getByRole('button', { name: it, exact: true })).toHaveAttribute('aria-pressed', 'true')
    await p.getByRole('button', { name: `Place in ${ta}` }).focus(); await p.keyboard.press('Enter')
    await expect(said(p)).toContainText(`${it} placed in ${ta}`); await expect(p.getByRole('button', { name: it, exact: true })).toBeFocused()
  }
  await expect(p.getByText('Every item is placed.')).toBeVisible()

  // ordering: the arrow keeps focus in its row
  ;[, q] = await find(p, 'dnd', (x) => x.body.mode === 'order')
  const firstRow = (await p.locator('ol > li').first().innerText()).split('\n').pop()!.trim()
  await p.getByRole('button', { name: `Move ${firstRow} down` }).focus(); await p.keyboard.press('Enter')
  await expect(said(p)).toContainText('moved to step 2'); await expect(p.getByRole('button', { name: `Move ${firstRow} down` })).toBeFocused()

  // labels on a topology: Enter on a role, then Enter on the port
  ;[, q] = await find(p, 'dnd', (x) => x.body.spots)
  const [[si, st]] = Object.entries(q.key.map) as [string, string][], role = q.body.targets.find((x: any) => x.id === st).text, port = q.body.items.find((x: any) => x.id === si).text
  await p.getByRole('button', { name: role, exact: true }).focus(); await p.keyboard.press('Enter')
  const spot = p.getByRole('button', { name: new RegExp(`^Port ${port.replace(/[/]/g, '.')}:`) }); await spot.focus(); await p.keyboard.press('Enter')
  await expect(spot).toHaveAttribute('aria-label', new RegExp(`: ${role}`))

  // lab: arrows on device tabs, Tab into the console, Tab completes, Esc leaves, Enter on a device opens it
  await find(p, 'config')
  await p.locator('[role=tab][aria-selected=true]').focus(); const before = await p.locator('[role=tab][aria-selected=true]').innerText()
  await p.keyboard.press('ArrowRight'); await expect(p.locator('[role=tab][aria-selected=true]')).not.toHaveText(before); await expect(p.locator('[role=tab][aria-selected=true]')).toBeFocused()
  await p.keyboard.press('Tab'); await expect.poll(() => focused(p)).toContain('TEXTAREA')
  await p.keyboard.type('ena'); await p.keyboard.press('Tab'); await expect.poll(() => focused(p)).toContain('TEXTAREA')
  await p.keyboard.press('Escape'); await expect(p.locator('[role=tab][aria-selected=true]')).toBeFocused()
  const node = p.locator('.react-flow__node-dev').first(), id = (await node.getAttribute('data-id'))!
  await node.focus(); await p.keyboard.press('Enter')
  await expect(p.locator('[role=tab][aria-selected=true]')).toHaveText(id); await expect.poll(() => focused(p)).toContain('TEXTAREA')
})
