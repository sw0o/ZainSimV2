import '@testing-library/jest-dom/vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, cleanup, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes, useLocation } from 'react-router'
import { afterEach, beforeAll, beforeEach, describe, expect, it } from 'vitest'
import { ToastHost } from '../ui'
import { STEPS } from './steps'
import Tour, { openTour, placeCard, tourSeen } from './Tour'

beforeAll(() => {
  globalThis.ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} } as any
  ;(globalThis as any).CSS ??= {}
  ;(globalThis as any).CSS.escape ??= (s: string) => s.replace(/[^\w-]/g, '\\$&')
  Element.prototype.scrollIntoView ??= () => {}
})
beforeEach(() => localStorage.clear())
afterEach(cleanup)

function mount(path = '/') {
  const qc = new QueryClient()
  qc.setQueryData(['me'], { id: 7, username: 'zain', display_name: 'Zain' })
  return render(<QueryClientProvider client={qc}><ToastHost><MemoryRouter initialEntries={[path]}>
    <Routes><Route path="*" element={<><Tour /><Where /></>} /></Routes>
  </MemoryRouter></ToastHost></QueryClientProvider>)
}
function Where() { return <output data-testid="path">{useLocation().pathname}</output> }

describe('placeCard', () => {
  const card = { w: 360, h: 220 }
  it('centres the card when there is no target', () => expect(placeCard(null, card, 1440, 900)).toEqual({ x: 540, y: 340, side: 'center' }))
  it('puts the card right of a sidebar item', () => expect(placeCard({ x: 10, y: 100, w: 200, h: 40 }, card, 1440, 900).side).toBe('right'))
  it('falls back to below on a narrow screen and stays inside it', () => {
    const p = placeCard({ x: 150, y: 8, w: 44, h: 44 }, { w: 366, h: 260 }, 390, 844)
    expect(p.side).toBe('bottom'); expect(p.x).toBeGreaterThanOrEqual(12); expect(p.x + 366).toBeLessThanOrEqual(390 - 12)
  })
  it('goes above when there is no room below', () => expect(placeCard({ x: 150, y: 780, w: 44, h: 44 }, { w: 366, h: 260 }, 390, 844).side).toBe('top'))
})

describe('Tour', () => {
  it('opens once on first launch, walks every step and remembers it', async () => {
    mount()
    expect(await screen.findByRole('dialog', { name: 'Welcome to ZainSim' }, { timeout: 2000 })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Show me around/ }))
    for (const s of STEPS.slice(1, -1)) { expect(screen.getByRole('dialog', { name: s.title })).toBeInTheDocument(); await userEvent.click(screen.getByRole('button', { name: /^Next/ })) }
    expect(screen.getByRole('dialog', { name: 'Settings' })).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /Start an assessment/ }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByTestId('path')).toHaveTextContent('/assessments')
    expect(tourSeen(7)).toBe(true)
    cleanup(); mount()
    await new Promise((r) => setTimeout(r, 600))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })
  it('skips with Escape, keeps keyboard navigation, and can be replayed', async () => {
    mount()
    await screen.findByRole('dialog', {}, { timeout: 2000 })
    await userEvent.keyboard('{ArrowRight}{ArrowRight}')
    expect(screen.getByRole('dialog', { name: 'Assessments' })).toBeInTheDocument()
    await userEvent.keyboard('{ArrowLeft}')
    expect(screen.getByRole('dialog', { name: 'Dashboard' })).toBeInTheDocument()
    await userEvent.keyboard('{Escape}')
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
    expect(screen.getByText(/Replay it any time from Settings/)).toBeInTheDocument()
    expect(tourSeen(7)).toBe(true)
    act(() => openTour())
    expect(screen.getByRole('dialog', { name: 'Welcome to ZainSim' })).toBeInTheDocument()
  })
})
