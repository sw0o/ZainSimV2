import { expect, test } from '@playwright/test'
import { join } from 'node:path'

const SHOT = join(__dirname, 'screenshots')

test('guided tour: first launch, spotlight, finish, replay', async ({ page: p }) => {
  const errors: string[] = []
  p.on('pageerror', (e) => errors.push(e.message))
  await p.goto('/')
  await p.getByRole('radio', { name: 'Create account' }).click()
  await p.getByLabel('Username').fill('tourist'); await p.getByLabel('Display name').fill('Tour Learner'); await p.getByLabel(/Password/).fill('e2e-generated-pass')
  await p.getByRole('button', { name: 'Create account', exact: true }).click()

  const card = p.getByRole('dialog')
  await expect(card).toHaveAccessibleName('Welcome to ZainSim')
  await p.waitForTimeout(500); await p.screenshot({ path: join(SHOT, 'tour-01-welcome.png') })
  await p.getByRole('button', { name: 'Show me around' }).click()

  // Each step with a target puts the spotlight on that nav item and the card beside it, inside the window.
  for (const [name, link] of [['Dashboard', '/'], ['Assessments', '/assessments'], ['Inside an attempt', '/assessments'], ['Study plan', '/study'], ['Skills', '/skills'], ['Results and benchmarks', '/benchmarks'], ['Lab engine', '/labs']]) {
    await expect(card).toHaveAccessibleName(name)
    await p.waitForTimeout(500)
    const spot = (await p.getByTestId('tour-spot').boundingBox())!, nav = (await p.locator(`nav [data-tour="${link}"]`).boundingBox())!
    expect(spot.x).toBeLessThanOrEqual(nav.x); expect(spot.y).toBeLessThanOrEqual(nav.y)
    expect(spot.x + spot.width).toBeGreaterThanOrEqual(nav.x + nav.width); expect(spot.y + spot.height).toBeGreaterThanOrEqual(nav.y + nav.height)
    const c = (await card.boundingBox())!
    expect(c.x).toBeGreaterThanOrEqual(spot.x + spot.width); expect(c.y).toBeGreaterThanOrEqual(0); expect(c.y + c.height).toBeLessThanOrEqual(900)
    if (name === 'Assessments') await p.screenshot({ path: join(SHOT, 'tour-02-spotlight.png') })
    await p.getByRole('button', { name: 'Next' }).click()
  }
  await expect(card).toHaveAccessibleName('Settings')
  await p.getByRole('button', { name: 'Start an assessment' }).click()
  await expect(p).toHaveURL(/\/assessments$/)
  await expect(p.getByRole('dialog')).toHaveCount(0)

  // Remembered for this account.
  await p.reload(); await expect(p.getByRole('heading', { name: 'Assessments' })).toBeVisible(); await p.waitForTimeout(800)
  await expect(p.getByRole('dialog')).toHaveCount(0)

  // Replay from Settings; Escape closes it.
  await p.getByRole('link', { name: 'Settings' }).click()
  await p.getByRole('button', { name: 'Replay the tour' }).click()
  await expect(card).toHaveAccessibleName('Welcome to ZainSim')
  await p.keyboard.press('Escape')
  await expect(p.getByRole('dialog')).toHaveCount(0)
  expect(errors).toEqual([])
})
