import '@testing-library/jest-dom/vitest'
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import Choice from './Choice'
import Dnd from './Dnd'
import Dropdown from './Dropdown'

afterEach(cleanup)
const opts = ['a', 'b', 'c', 'd', 'e'].map((id) => ({ id, text: 'Option ' + id }))
function Host({ C, q, spy }: any) { const [v, set] = useState<any>(null); return <C q={q} value={v} onChange={(x: any) => { set(x); spy(x) }} /> }

describe('Choice', () => {
  it('replaces a single answer', async () => { const spy = vi.fn(); render(<Host C={Choice} q={{ code: 'q', body: { options: opts, select: 1 } }} spy={spy} />); await userEvent.click(screen.getByText('Option a')); await userEvent.click(screen.getByText('Option c')); expect(spy).toHaveBeenLastCalledWith({ selected: ['c'] }) })
  it('limits multiple answers and toggles', async () => { const spy = vi.fn(); render(<Host C={Choice} q={{ code: 'q', body: { options: opts, select: 2 } }} spy={spy} />); for (const x of ['a', 'b', 'c']) await userEvent.click(screen.getByText('Option ' + x)); expect(spy).toHaveBeenLastCalledWith({ selected: ['b', 'c'] }); await userEvent.click(screen.getByText('Option b')); expect(spy).toHaveBeenLastCalledWith({ selected: ['c'] }); expect(screen.getByText(/1 of 2 selected/)).toBeInTheDocument() })
  it('is inert when locked', async () => { const spy = vi.fn(); render(<Choice q={{ code: 'q', body: { options: opts, select: 1 } }} value={null} onChange={spy} locked />); await userEvent.click(screen.getByText('Option a')); expect(spy).not.toHaveBeenCalled() })
})
describe('Dropdown', () => {
  it('fills blanks', async () => { const spy = vi.fn(); render(<Host C={Dropdown} q={{ body: { template: 'ip route {{a}} {{b}}', code: true, blanks: { a: ['x', 'y'], b: ['1', '2'] } } }} spy={spy} />); await userEvent.selectOptions(screen.getByLabelText('Blank a'), 'y'); await userEvent.selectOptions(screen.getByLabelText('Blank b'), '1'); expect(spy).toHaveBeenLastCalledWith({ blanks: { a: 'y', b: '1' } }) })
})
describe('Drag and drop without a pointer', () => {
  const items = [{ id: 'i1', text: 'RIP' }, { id: 'i2', text: 'OSPF' }]
  it('classifies with select and place', async () => { const spy = vi.fn(); render(<Host C={Dnd} q={{ body: { mode: 'classify', items, targets: [{ id: 't1', text: 'Distance vector' }, { id: 't2', text: 'Link state' }] } }} spy={spy} />); await userEvent.click(screen.getByText('RIP')); await userEvent.click(screen.getByLabelText('Place in Distance vector')); await userEvent.click(screen.getByText('OSPF')); await userEvent.click(screen.getByLabelText('Place in Link state')); expect(spy).toHaveBeenLastCalledWith({ map: { i1: 't1', i2: 't2' } }) })
  it('keeps one item per target when matching', async () => { const spy = vi.fn(); render(<Host C={Dnd} q={{ body: { mode: 'match', items, targets: [{ id: 't1', text: 'T' }, { id: 't2', text: 'U' }] } }} spy={spy} />); await userEvent.click(screen.getByText('RIP')); await userEvent.click(screen.getByLabelText('Place in T')); await userEvent.click(screen.getByText('OSPF')); await userEvent.click(screen.getByLabelText('Place in T')); expect(spy).toHaveBeenLastCalledWith({ map: { i2: 't1' } }) })
  it('selects and places with the keyboard alone', async () => { const u = userEvent.setup(), spy = vi.fn(); render(<Host C={Dnd} q={{ body: { mode: 'classify', items, targets: [{ id: 't1', text: 'Distance vector' }, { id: 't2', text: 'Link state' }] } }} spy={spy} />); screen.getByRole('button', { name: 'RIP' }).focus(); await u.keyboard('{Enter}'); await waitFor(() => expect(screen.getByRole('button', { name: 'RIP' })).toHaveAttribute('aria-pressed', 'true')); await u.tab(); expect(screen.getByRole('button', { name: 'OSPF' })).toHaveFocus(); await u.tab(); expect(screen.getByLabelText('Place in Distance vector')).toHaveFocus(); await u.keyboard('{Enter}'); await waitFor(() => expect(spy).toHaveBeenLastCalledWith({ map: { i1: 't1' } })) })
  it('cancels a selection with Escape', async () => { render(<Host C={Dnd} q={{ body: { mode: 'classify', items, targets: [{ id: 't1', text: 'T' }] } }} spy={vi.fn()} />); screen.getByRole('button', { name: 'RIP' }).focus(); await userEvent.keyboard('{Enter}'); await userEvent.keyboard('{Escape}'); expect(screen.getByRole('button', { name: 'RIP' })).toHaveAttribute('aria-pressed', 'false'); expect(screen.queryByLabelText('Place in T')).toBeNull() })
  it('orders with buttons', async () => { const spy = vi.fn(); render(<Host C={Dnd} q={{ body: { mode: 'order', items, targets: [] } }} spy={spy} />); await userEvent.click(screen.getByLabelText('Move OSPF up')); expect(spy).toHaveBeenLastCalledWith({ order: ['i2', 'i1'] }) })
})
