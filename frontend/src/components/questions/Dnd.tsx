import { DndContext, KeyboardSensor, PointerSensor, closestCenter, pointerWithin, useDraggable, useDroppable, useSensor, useSensors, type CollisionDetection, type DragEndEvent } from '@dnd-kit/core'
import { SortableContext, arrayMove, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import { ArrowDown, ArrowUp, GripVertical, RotateCcw } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useAnnounce } from '../../lib/a11y'
import Topology from '../Topology'
import { Button, cx } from '../ui'

type P = { q: any; value: any; onChange: (v: any) => void; locked?: boolean; correct?: any }
/** Readable drag announcements. dnd-kit would otherwise read internal ids such as "i4" and "pool". */
const speak = (name: (id: string) => string | undefined, zone: (id: string) => string | undefined) => ({
  onDragStart: ({ active }: any) => `Picked up ${name(String(active.id))}.`,
  onDragOver: ({ active, over }: any) => (over ? `${name(String(active.id))} is over ${zone(String(over.id))}.` : `${name(String(active.id))} is not over a target.`),
  onDragEnd: ({ active, over }: any) => (over ? `${name(String(active.id))} dropped on ${zone(String(over.id))}.` : `${name(String(active.id))} dropped outside any target.`),
  onDragCancel: ({ active }: any) => `Moving ${name(String(active.id))} was cancelled.`,
})
/** Focus the chip with this id once React has re-rendered it in its new place. */
// Focus follows a placed item two frames later, once React has moved it. Skipped if the question
// has been left in the meantime, so focus never jumps into a different question's chips.
const refocus = (alive: { current: boolean }, sel: string) => requestAnimationFrame(() => requestAnimationFrame(() => { if (alive.current) document.querySelector<HTMLElement>(sel)?.focus() }))
const coll: CollisionDetection = (a) => { const p = pointerWithin(a); return p.length ? p : closestCenter(a) }

function Chip({ id, text, locked, picked, onPick, tone, hint }: { id: string; text: string; locked?: boolean; picked?: boolean; onPick: () => void; tone?: string; hint?: string }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({ id, disabled: locked })
  // Pointer dragging only. With the keyboard, Enter or Space selects the chip (a normal button press)
  // and a target is chosen afterwards, which is easier to follow with a screen reader than keyboard dragging.
  const { onKeyDown: _k, ...pointer } = (listeners ?? {}) as any
  return <button type="button" ref={setNodeRef} {...attributes} {...pointer} data-chip={id} aria-roledescription={undefined} aria-describedby={hint} onClick={onPick} disabled={locked} aria-pressed={locked ? undefined : !!picked} style={{ transform: CSS.Translate.toString(transform), zIndex: isDragging ? 60 : undefined, touchAction: 'none' }}
    className={cx('inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm transition-colors', isDragging && 'relative shadow-xl', picked ? 'border-primary-ink bg-primary-soft' : tone === 'ok' ? 'border-ok bg-ok-soft' : tone === 'err' ? 'border-err bg-err-soft' : 'border-line2 bg-surface hover:border-primary-ink')}>{!locked && <GripVertical size={14} aria-hidden className="shrink-0 text-muted" />}<span>{text}</span>{tone && <span className="sr-only">{tone === 'ok' ? ', correct' : ', incorrect'}</span>}</button>
}
function Zone({ id, children, label, onPlace, armed, className }: { id: string; children: ReactNode; label: string; onPlace: () => void; armed: boolean; className?: string }) {
  const { setNodeRef, isOver } = useDroppable({ id })
  return <div ref={setNodeRef} role="group" aria-label={label} onClick={(e) => { if (armed && !(e.target as HTMLElement).closest('button[aria-pressed]')) onPlace() }} className={cx('rounded-[10px] border border-dashed transition-colors', isOver ? 'border-primary-ink bg-primary-soft' : armed ? 'border-primary-ink/60' : 'border-line2', className)}>{children}</div>
}

function Place({ q, value, onChange, locked, correct }: P) {
  const alive = useRef(true)
  useEffect(() => { alive.current = true; return () => { alive.current = false } }, [])
  const b = q.body, single = b.mode !== 'classify'
  const map: Record<string, string> = value?.map ?? {}
  const [pick, setPick] = useState<string | null>(null)
  const say = useAnnounce()
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }))
  const item = (id: string) => b.items.find((i: any) => i.id === id)?.text
  const zone = (id: string) => (id === 'pool' ? 'unplaced items' : b.targets.find((t: any) => t.id === id)?.text)
  const put = (it: string, target: string | null, fromKeys = false) => {
    const m = { ...map }
    delete m[it]
    let bumped: string | undefined
    if (target && target !== 'pool') { if (single) for (const k of Object.keys(m)) if (m[k] === target) { delete m[k]; bumped = k } m[it] = target }
    onChange({ map: m }); setPick(null)
    say(target && target !== 'pool' ? `${item(it)} placed in ${zone(target)}.${bumped ? ` ${item(bumped)} went back to unplaced items.` : ''} ${b.items.length - Object.keys(m).length} left to place.` : `${item(it)} moved back to unplaced items.`)
    if (fromKeys) refocus(alive, `[data-chip="${it}"]`)
  }
  const choose = (id: string) => {
    const off = pick === id
    setPick(off ? null : id)
    say(off ? `${item(id)} deselected.` : `${item(id)} selected. Tab to a Place here button to put it in a target, or press Escape to cancel.`)
  }
  useEffect(() => { if (!pick) return; const h = (e: KeyboardEvent) => { if (e.key === 'Escape') { setPick(null); say('Selection cancelled.') } }; addEventListener('keydown', h); return () => removeEventListener('keydown', h) }, [pick, say])
  const end = (e: DragEndEvent) => { if (e.over) put(String(e.active.id), String(e.over.id)) }
  const tone = (i: string) => (correct ? (correct.map[i] === map[i] ? 'ok' : 'err') : undefined)
  const name = (id: string) => b.targets.find((t: any) => t.id === id)?.text
  const chip = (i: any) => <div key={i.id}><Chip id={i.id} text={i.text} locked={locked} picked={pick === i.id} onPick={() => choose(i.id)} tone={tone(i.id)} hint={`dnd-help-${q.code}`} />{correct && tone(i.id) === 'err' && <div className="mt-0.5 text-xs text-ok">Correct: {name(correct.map[i.id])}</div>}</div>
  const pool = b.items.filter((i: any) => !map[i.id])
  return <DndContext sensors={sensors} collisionDetection={coll} onDragEnd={end} accessibility={{ announcements: speak(item, zone), screenReaderInstructions: { draggable: '' } }}>
    <p id={`dnd-help-${q.code}`} className="mb-3 text-[13px] text-muted">Drag each item, or select it and then choose a target. Keyboard: Tab to an item, press Enter to select it, then Tab to a target’s “Place here” button. Escape cancels.</p>
    <div className="grid gap-5 lg:grid-cols-[minmax(220px,2fr)_3fr]">
      <Zone id="pool" label="Unplaced items" onPlace={() => pick && put(pick, null)} armed={!!pick && !!map[pick!]} className="flex min-h-20 flex-wrap content-start gap-2 p-3">{pool.map(chip)}{!pool.length && <span className="p-2 text-sm text-muted">Every item is placed.</span>}{pick && map[pick] && <Button size="sm" variant="outline" onClick={() => put(pick, null, true)} aria-label={`Move ${item(pick)} back to unplaced items`}>Move back here</Button>}</Zone>
      <div className={cx('grid gap-3', !single && 'sm:grid-cols-2')}>{b.targets.map((t: any) => {
        const inside = b.items.filter((i: any) => map[i.id] === t.id)
        return <Zone key={t.id} id={t.id} label={`Target ${t.text}`} onPlace={() => pick && put(pick, t.id)} armed={!!pick} className={cx('p-3', single ? 'flex min-h-14 flex-wrap items-center justify-between gap-3' : 'min-h-24')}>
          <div className={cx('text-sm font-medium', !single && 'mb-2')}>{t.text}</div><div className="flex flex-wrap items-center gap-2">{inside.map(chip)}{pick && map[pick] !== t.id && <Button size="sm" variant="outline" onClick={() => put(pick, t.id, true)} aria-label={`Place in ${t.text}`} aria-description={`Places ${item(pick)}`}>Place here</Button>}</div></Zone>
      })}</div></div>
    {!locked && Object.keys(map).length > 0 && <Button size="sm" variant="ghost" className="mt-3" onClick={() => { onChange({ map: {} }); setPick(null); say('All items moved back to unplaced items.') }}><RotateCcw size={14} aria-hidden />Clear</Button>}
  </DndContext>
}

/** Labels are dragged onto port positions drawn on the topology. */
function Label({ q, value, onChange, locked, correct }: P) {
  const b = q.body
  const map: Record<string, string> = value?.map ?? {}
  const [pick, setPick] = useState<string | null>(null)
  const say = useAnnounce()
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }))
  const name = (id: string) => b.targets.find((t: any) => t.id === id)?.text
  const port = (id: string) => b.items.find((i: any) => i.id === id)?.text
  const put = (spot: string, label: string | null) => {
    const m = { ...map }; if (label) m[spot] = label; else delete m[spot]; onChange({ map: m })
    say(label ? `${port(spot)} set to ${name(label)}. ${b.items.length - Object.keys(m).length} ports left.` : `${port(spot)} cleared.`)
  }
  const choose = (id: string) => { const off = pick === id; setPick(off ? null : id); say(off ? `${name(id)} deselected.` : `${name(id)} selected. Tab to a port on the topology and press Enter to assign it. The role stays selected for more ports; press Escape when done.`) }
  useEffect(() => { if (!pick) return; const h = (e: KeyboardEvent) => { if (e.key === 'Escape') { setPick(null); say('Role deselected.') } }; addEventListener('keydown', h); return () => removeEventListener('keydown', h) }, [pick, say])
  const spots = b.items.map((i: any) => ({ id: i.id, x: b.spots[i.id][0], y: b.spots[i.id][1], content: <SpotZone key={i.id} id={i.id} text={i.text} label={map[i.id] ? name(map[i.id]) : undefined} armed={pick ? name(pick) : undefined} locked={locked} bad={correct ? correct.map[i.id] !== map[i.id] : undefined} right={correct ? name(correct.map[i.id]) : undefined} onClick={() => !locked && (pick ? put(i.id, pick) : map[i.id] && put(i.id, null))} /> }))
  return <DndContext sensors={sensors} collisionDetection={pointerWithin} onDragEnd={(e) => { if (e.over) put(String(e.over.id), String(e.active.id)) }} accessibility={{ announcements: speak(name, port), screenReaderInstructions: { draggable: '' } }}>
    <p id={`dnd-help-${q.code}`} className="mb-3 text-[13px] text-muted">Drag a role onto each marked port, or select a role and then the port. Select a placed port without a role selected to clear it. Keyboard: Enter on a role, then Tab to a port and press Enter.</p>
    <div className="mb-3 flex flex-wrap gap-2" role="group" aria-label="Port roles">{b.targets.map((t: any) => <Chip key={t.id} id={t.id} text={t.text} locked={locked} picked={pick === t.id} onPick={() => choose(t.id)} hint={`dnd-help-${q.code}`} />)}</div>
    <Topology topo={b.topo} height={470} spots={spots} label="Topology with port positions" />
  </DndContext>
}
function SpotZone({ id, text, label, armed, onClick, bad, right, locked }: { id: string; text: string; label?: string; armed?: string; onClick: () => void; bad?: boolean; right?: string; locked?: boolean }) {
  const { setNodeRef, isOver } = useDroppable({ id })
  const abbr: Record<string, string> = { 'Root port': 'Root', Designated: 'Desg', 'Non-designated': 'Non-D' }
  const action = locked || bad !== undefined ? '' : armed ? `. Press to set ${armed}` : label ? '. Press to clear' : ''
  const verdict = bad === undefined ? '' : bad ? `, incorrect, correct is ${right}` : ', correct'
  return <button type="button" ref={setNodeRef} onClick={onClick} aria-label={`Port ${text}: ${label ?? 'empty'}${verdict}${action}`} aria-disabled={locked || undefined} style={{ pointerEvents: 'all' }} className={cx('min-w-14 rounded-md border px-1.5 py-1 text-[10px] leading-tight font-semibold shadow', bad === undefined ? (label ? 'border-primary bg-primary text-white' : isOver || !!armed ? 'border-primary-ink bg-primary-soft text-ink' : 'border-dashed border-line2 bg-surface text-muted') : bad ? 'border-err bg-err-soft text-ink' : 'border-ok bg-ok-soft text-ink')}><span className="block font-mono font-normal">{text}</span>{label ? (abbr[label] ?? label) : '?'}{bad && right ? ` → ${abbr[right] ?? right}` : ''}</button>
}

function Row({ id, text, i, n, move, locked, tone, right }: { id: string; text: string; i: number; n: number; move: (d: number, el: HTMLElement) => void; locked?: boolean; tone?: string; right?: string }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id, disabled: locked })
  return <li ref={setNodeRef} style={{ transform: CSS.Translate.toString(transform), transition }} className={cx('flex items-center gap-3 rounded-[10px] border bg-raised px-3 py-2.5', isDragging && 'relative z-10 shadow-xl', tone === 'ok' ? 'border-ok bg-ok-soft' : tone === 'err' ? 'border-err bg-err-soft' : 'border-line')}>
    <span className="tnum grid size-7 shrink-0 place-items-center rounded-md bg-inset text-sm font-semibold" aria-hidden>{i + 1}</span><span className="min-w-0 flex-1 text-[15px]"><span className="sr-only">Step {i + 1}: </span>{text}{tone && <span className="sr-only">{tone === 'ok' ? ', correct position' : ', wrong position'}</span>}{right && <span className="block text-xs text-ok">Correct here: {right}</span>}</span>
    {!locked && <><Button size="sm" variant="ghost" aria-label={`Move ${text} up`} disabled={i === 0} data-move="up" onClick={(e) => move(-1, e.currentTarget)}><ArrowUp size={15} aria-hidden /></Button><Button size="sm" variant="ghost" aria-label={`Move ${text} down`} disabled={i === n - 1} data-move="down" onClick={(e) => move(1, e.currentTarget)}><ArrowDown size={15} aria-hidden /></Button><button type="button" {...attributes} {...listeners} aria-roledescription="sortable step" aria-label={`Drag ${text}. Space to pick up, arrows to move, Space to drop`} style={{ touchAction: 'none' }} className="cursor-grab rounded p-1.5 text-muted"><GripVertical size={16} aria-hidden /></button></>}
  </li>
}
function Order({ q, value, onChange, locked, correct }: P) {
  const ids: string[] = value?.order?.length ? value.order : q.body.items.map((i: any) => i.id)
  const name = (id: string) => q.body.items.find((x: any) => x.id === id).text
  const say = useAnnounce()
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 5 } }), useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }))
  const at = (id: string) => `position ${ids.indexOf(id) + 1} of ${ids.length}`
  const order = { onDragStart: ({ active }: any) => `Picked up ${name(String(active.id))}, ${at(String(active.id))}.`, onDragOver: ({ active, over }: any) => (over ? `${name(String(active.id))} is over ${at(String(over.id))}.` : undefined), onDragEnd: ({ active, over }: any) => (over ? `${name(String(active.id))} dropped at ${at(String(over.id))}.` : `${name(String(active.id))} dropped.`), onDragCancel: ({ active }: any) => `Cancelled. ${name(String(active.id))} stays at ${at(String(active.id))}.` }
  const move = (i: number, d: number, el: HTMLElement) => {
    const id = ids[i], to = i + d
    onChange({ order: arrayMove(ids, i, to) })
    say(`${name(id)} moved to step ${to + 1} of ${ids.length}.`)
    // Keep focus on an arrow of the same row; if this arrow is now disabled, use the other one.
    const row = el.closest('li')
    requestAnimationFrame(() => { const want = row?.querySelector<HTMLButtonElement>(`[data-move="${d < 0 ? 'up' : 'down'}"]`), other = row?.querySelector<HTMLButtonElement>(`[data-move="${d < 0 ? 'down' : 'up'}"]`); (want && !want.disabled ? want : other)?.focus() })
  }
  return <DndContext sensors={sensors} collisionDetection={closestCenter} accessibility={{ announcements: order, screenReaderInstructions: { draggable: 'Press Space to pick up the step, the arrow keys to move it, and Space again to drop it. Escape cancels.' } }} onDragEnd={({ active, over }) => { if (over && active.id !== over.id) onChange({ order: arrayMove(ids, ids.indexOf(String(active.id)), ids.indexOf(String(over.id))) }) }}>
    <p className="mb-3 text-[13px] text-muted">Put the steps in order, first at the top. Use the arrows or drag the handle. {!value?.order?.length && !locked && 'Move any step to record an answer.'}</p>
    <SortableContext items={ids} strategy={verticalListSortingStrategy}><ol className="space-y-2" aria-label="Steps, first at the top">{ids.map((id, i) => <Row key={id} id={id} text={name(id)} i={i} n={ids.length} locked={locked} tone={correct ? (correct.order[i] === id ? 'ok' : 'err') : undefined} right={correct && correct.order[i] !== id ? name(correct.order[i]) : undefined} move={(d, el) => move(i, d, el)} />)}</ol></SortableContext>
    {!locked && !value?.order?.length && <Button size="sm" variant="outline" className="mt-3" onClick={() => onChange({ order: ids })}>Use this order as my answer</Button>}
  </DndContext>
}
export default function Dnd(p: P) { return p.q.body.mode === 'order' ? <Order {...p} /> : p.q.body.spots ? <Label {...p} /> : <Place {...p} /> }
