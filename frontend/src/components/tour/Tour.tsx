import { ArrowLeft, ArrowRight, X } from 'lucide-react'
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { useMe } from '../../lib/session'
import { Button, cx, useToast } from '../ui'
import { STEPS } from './steps'
import './tour.css'

/* ---------- persistence: one flag per account, kept in this browser ---------- */
const KEY = (user: number | string) => `zainsim-tour-v1:${user}`
export function tourSeen(user: number | string) { try { return localStorage.getItem(KEY(user)) === 'done' } catch { return true } }
export function markTourSeen(user: number | string) { try { localStorage.setItem(KEY(user), 'done') } catch { /* private mode: the tour may show again */ } }

/** Replay the tour from anywhere (Settings uses it). */
const EVENT = 'zainsim:tour'
export function openTour() { window.dispatchEvent(new Event(EVENT)) }

/* ---------- geometry ---------- */
type Rect = { x: number; y: number; w: number; h: number }
const PAD = 6, GAP = 16, EDGE = 12

function targetRect(id?: string): Rect | null {
  if (!id) return null
  const el = document.querySelector<HTMLElement>(`[data-tour="${CSS.escape(id)}"]`)
  if (!el) return null
  const r = el.getBoundingClientRect()
  if (!r.width || !r.height) return null
  return { x: r.left - PAD, y: r.top - PAD, w: r.width + PAD * 2, h: r.height + PAD * 2 }
}

/** Put the card to the right of the target, else below, else above; always inside the viewport. */
export function placeCard(t: Rect | null, card: { w: number; h: number }, vw: number, vh: number) {
  const clampX = (x: number) => Math.max(EDGE, Math.min(x, vw - card.w - EDGE))
  const clampY = (y: number) => Math.max(EDGE, Math.min(y, vh - card.h - EDGE))
  if (!t) return { x: clampX((vw - card.w) / 2), y: clampY((vh - card.h) / 2), side: 'center' as const }
  if (t.x + t.w + GAP + card.w <= vw - EDGE) return { x: t.x + t.w + GAP, y: clampY(t.y + t.h / 2 - card.h / 2), side: 'right' as const }
  if (t.y + t.h + GAP + card.h <= vh - EDGE) return { x: clampX(t.x + t.w / 2 - card.w / 2), y: t.y + t.h + GAP, side: 'bottom' as const }
  return { x: clampX(t.x + t.w / 2 - card.w / 2), y: clampY(t.y - GAP - card.h), side: 'top' as const }
}

/* ---------- component ---------- */
export default function Tour() {
  const me = useMe(), user = me.data?.id
  const [open, setOpen] = useState(false)
  const [i, setI] = useState(0)
  const [replay, setReplay] = useState(false)

  // First launch for this account: open after the screen has settled.
  useEffect(() => {
    if (user == null || tourSeen(user)) return
    const t = setTimeout(() => { setI(0); setReplay(false); setOpen(true) }, 450)
    return () => clearTimeout(t)
  }, [user])
  useEffect(() => {
    const on = () => { setI(0); setReplay(true); setOpen(true) }
    window.addEventListener(EVENT, on)
    return () => window.removeEventListener(EVENT, on)
  }, [])

  if (!open || user == null) return null
  return <TourView i={i} setI={setI} replay={replay} onClose={() => { markTourSeen(user); setOpen(false) }} />
}

function TourView({ i, setI, replay, onClose }: { i: number; setI: (n: number) => void; replay: boolean; onClose: () => void }) {
  const step = STEPS[i], last = i === STEPS.length - 1, nav = useNavigate(), toast = useToast()
  const cardRef = useRef<HTMLDivElement>(null), restore = useRef<Element | null>(null)
  const [rect, setRect] = useState<Rect | null>(null)
  const [pos, setPos] = useState<{ x: number; y: number; side: string } | null>(null)

  const measure = useCallback(() => {
    const r = targetRect(step.target)
    setRect(r)
    const c = cardRef.current
    if (c) setPos(placeCard(r, { w: c.offsetWidth, h: c.offsetHeight }, window.innerWidth, window.innerHeight))
  }, [step.target])

  useLayoutEffect(() => {
    // Bring a highlighted nav item into view first (the top bar scrolls sideways on small screens).
    if (step.target) document.querySelector(`[data-tour="${CSS.escape(step.target)}"]`)?.scrollIntoView({ block: 'nearest', inline: 'nearest' })
    measure()
  }, [measure, step.target])
  useEffect(() => {
    window.addEventListener('resize', measure)
    const ro = new ResizeObserver(measure)
    if (cardRef.current) ro.observe(cardRef.current)
    return () => { window.removeEventListener('resize', measure); ro.disconnect() }
  }, [measure])

  // Focus: move into the card, give it back when the tour closes.
  useEffect(() => { restore.current = document.activeElement; return () => { (restore.current as HTMLElement | null)?.focus?.() } }, [])
  useEffect(() => { cardRef.current?.querySelector<HTMLElement>('[data-primary]')?.focus({ preventScroll: true }) }, [i])

  const skip = () => { onClose(); if (!replay) toast('info', 'Tour skipped. Replay it any time from Settings.') }
  const finish = (to?: string) => { onClose(); if (to) nav(to) }
  const next = () => (last ? finish() : setI(i + 1))
  const back = () => i > 0 && setI(i - 1)

  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'Escape') { e.preventDefault(); skip() }
    else if (e.key === 'ArrowRight') { e.preventDefault(); next() }
    else if (e.key === 'ArrowLeft') { e.preventDefault(); back() }
    else if (e.key === 'Tab') {
      // Keep keyboard focus inside the card while the tour is open.
      const f = [...(cardRef.current?.querySelectorAll<HTMLElement>('button:not([disabled])') ?? [])]
      if (!f.length) return
      const first = f[0], end = f[f.length - 1]
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); end.focus() }
      else if (!e.shiftKey && document.activeElement === end) { e.preventDefault(); first.focus() }
    }
  }

  const I = step.icon
  // With no target the spotlight shrinks to a point in the middle, so the whole screen dims.
  const hole = rect ?? { x: window.innerWidth / 2, y: window.innerHeight / 2, w: 0, h: 0 }
  return <div className="tour-root fixed inset-0 z-[60]" onKeyDown={onKey}>
    {/* Click-blocker. The dim layer is the spotlight's own shadow. */}
    <div className="absolute inset-0" aria-hidden />
    <div className="tour-spot pointer-events-none fixed" aria-hidden data-testid="tour-spot"
      style={{ left: hole.x, top: hole.y, width: hole.w, height: hole.h, borderRadius: rect ? 12 : 999, outlineColor: rect ? undefined : 'transparent' }} />
    <div ref={cardRef} role="dialog" aria-modal="true" aria-labelledby="tour-title" aria-describedby="tour-body"
      className={cx('tour-card fixed w-[min(372px,calc(100vw-24px))]', pos ? 'opacity-100' : 'opacity-0')}
      style={{ left: pos?.x ?? 0, top: pos?.y ?? 0 }}>
      <div className="mb-4 flex gap-1" role="tablist" aria-label="Tour steps">{STEPS.map((s, n) =>
        <button key={s.id} role="tab" aria-selected={n === i} aria-label={`Step ${n + 1}: ${s.title}`} tabIndex={-1} onClick={() => setI(n)}
          className="group h-3 flex-1 py-1"><span className={cx('block h-1 rounded-full transition-colors duration-300', n <= i ? 'bg-primary' : 'bg-line2 group-hover:bg-muted')} /></button>)}</div>
      <div key={step.id} className="tour-step">
        <div className="flex items-start gap-3.5">
          <div className="tour-icon grid size-11 shrink-0 place-items-center rounded-xl text-white"><I size={21} /></div>
          <div className="min-w-0 flex-1 pt-0.5">
            <div className="text-xs font-medium tracking-wide text-muted uppercase tnum">Step {i + 1} of {STEPS.length}</div>
            <h2 id="tour-title" className="mt-0.5 text-[17px] leading-6 font-semibold tracking-tight">{step.title}</h2>
          </div>
          <button onClick={skip} aria-label="Close tour" className="-mt-1 -mr-1 rounded-md p-1 text-muted hover:bg-raised hover:text-ink"><X size={17} /></button>
        </div>
        <p id="tour-body" className="mt-3 text-sm leading-relaxed text-ink2 [&_strong]:font-semibold [&_strong]:text-ink">{step.body}</p>
        {step.facts && <ul className="mt-3 flex flex-wrap gap-1.5" aria-label="Key facts">{step.facts.map((f) => <li key={f} className="rounded-full border border-line bg-inset px-2.5 py-0.5 text-xs text-ink2">{f}</li>)}</ul>}
      </div>
      <div className="mt-5 flex items-center justify-between gap-3">
        {i === 0
          ? <Button variant="ghost" size="sm" className="-ml-2" onClick={skip}>Skip tour</Button>
          : <Button variant="ghost" size="sm" className="-ml-2" onClick={back} aria-label="Previous step"><ArrowLeft size={15} />Back</Button>}
        {last
          ? <Button size="sm" data-primary onClick={() => finish('/assessments')}>Start an assessment<ArrowRight size={15} /></Button>
          : <Button size="sm" data-primary onClick={next}>{i === 0 ? 'Show me around' : 'Next'}<ArrowRight size={15} /></Button>}
      </div>
      {last && <button onClick={() => finish()} className="mt-2.5 w-full text-center text-[13px] text-muted hover:text-ink">Finish and stay here</button>}
    </div>
  </div>
}
