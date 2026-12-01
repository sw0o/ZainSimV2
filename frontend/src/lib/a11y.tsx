import { createContext, useCallback, useContext, useEffect, useRef, useState, type KeyboardEvent, type ReactNode } from 'react'

/**
 * Screen-reader announcements. Two visually hidden live regions live once at the app root.
 * `polite` waits for the reader to finish; `assertive` interrupts (time warnings, failures).
 * The same text twice in a row is still read, because the region is cleared first.
 */
type Say = (text: string, urgency?: 'polite' | 'assertive') => void
const Ctx = createContext<Say>(() => {})
export const useAnnounce = () => useContext(Ctx)

export function Announcer({ children }: { children: ReactNode }) {
  const [msg, setMsg] = useState({ polite: '', assertive: '' })
  const timers = useRef<Record<string, ReturnType<typeof setTimeout>>>({})
  const say = useCallback<Say>((text, urgency = 'polite') => {
    clearTimeout(timers.current[urgency])
    setMsg((m) => ({ ...m, [urgency]: '' }))
    timers.current[urgency] = setTimeout(() => {
      setMsg((m) => ({ ...m, [urgency]: text }))
      // Clear later so stale text is not found again when a reader browses the page.
      timers.current[urgency] = setTimeout(() => setMsg((m) => (m[urgency] === text ? { ...m, [urgency]: '' } : m)), 7000)
    }, 60)
  }, [])
  return <Ctx.Provider value={say}>{children}
    <div className="sr-only" aria-live="polite" aria-atomic="true" data-testid="announce-polite">{msg.polite}</div>
    <div className="sr-only" aria-live="assertive" aria-atomic="true" data-testid="announce-assertive">{msg.assertive}</div>
  </Ctx.Provider>
}

/**
 * Arrow-key movement for a group of buttons that act as one control (radio groups, tab lists).
 * Only the selected item is in the Tab order; arrows, Home and End move focus and, by default,
 * select. Attach `onKeyDown` to the container and `tabIndex` from `tab(i)` to each item.
 */
export function roving(selected: number, onMove?: (i: number) => void, orientation: 'horizontal' | 'vertical' | 'both' = 'both') {
  const onKeyDown = (e: KeyboardEvent<HTMLElement>) => {
    const items = [...e.currentTarget.querySelectorAll<HTMLElement>('[data-roving]')].filter((x) => !(x as HTMLButtonElement).disabled)
    const at = items.indexOf(document.activeElement as HTMLElement)
    if (at < 0 || !items.length) return
    const next = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 } as Record<string, number>
    let to = -1
    if (e.key in next) {
      if (orientation === 'horizontal' && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) return
      if (orientation === 'vertical' && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) return
      to = (at + next[e.key] + items.length) % items.length
    } else if (e.key === 'Home') to = 0
    else if (e.key === 'End') to = items.length - 1
    else return
    e.preventDefault()
    items[to].focus()
    if (onMove) onMove(Number(items[to].dataset.roving))
    else items[to].click()
  }
  const tab = (i: number) => ({ tabIndex: i === (selected < 0 ? 0 : selected) ? 0 : -1, 'data-roving': i })
  return { onKeyDown, tab }
}

/** Sets the window title, so the browser tab and screen readers name the current page. */
export function usePageTitle(title: string | undefined) {
  useEffect(() => { if (title) document.title = `${title} · ZainSim` }, [title])
}

/** Focus an element once no dialog is open. A dialog that animates out keeps focus until it
 *  really closes and then returns it to its opener, which would undo an earlier focus move. */
export function focusWhenFree(id: string) {
  let n = 0
  const f = () => { if (document.querySelector('dialog[open]') && n++ < 90) { requestAnimationFrame(f); return } document.getElementById(id)?.focus({ preventScroll: true }) }
  requestAnimationFrame(f)
}
