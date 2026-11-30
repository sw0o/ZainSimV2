import { DndContext, KeyboardSensor, PointerSensor, closestCenter, pointerWithin, useDraggable, useDroppable, useSensor, useSensors, type CollisionDetection, type DragEndEvent } from '@dnd-kit/core'
import { SortableContext, arrayMove, sortableKeyboardCoordinates, useSortable, verticalListSortingStrategy } from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import { ArrowDown, ArrowUp, GripVertical, RotateCcw } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import Topology from '../Topology'
import { Button, cx } from '../ui'

type P = { q: any; value: any; onChange: (v: any) => void; locked?: boolean; correct?: any }
const coll: CollisionDetection = (a) => { const p = pointerWithin(a); return p.length ? p : closestCenter(a) }

function Chip({ id, text, locked, picked, onPick, tone }: { id: string; text: string; locked?: boolean; picked?: boolean; onPick: () => void; tone?: string }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({ id, disabled: locked })
  return <button ref={setNodeRef} {...attributes} {...listeners} onClick={onPick} disabled={locked} aria-pressed={picked} style={{ transform: CSS.Translate.toString(transform), zIndex: isDragging ? 60 : undefined, touchAction: 'none' }}
    className={cx('inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-left text-sm transition-colors', isDragging && 'relative shadow-xl', picked ? 'border-primary-ink bg-primary-soft' : tone === 'ok' ? 'border-ok bg-ok-soft' : tone === 'err' ? 'border-err bg-err-soft' : 'border-line2 bg-surface hover:border-primary-ink')}>{!locked && <GripVertical size={14} className="shrink-0 text-muted" />}<span>{text}</span></button>
}
function Zone({ id, children, label, onPlace, armed, className }: { id: string; children: ReactNode; label: string; onPlace: () => void; armed: boolean; className?: string }) {
  const { setNodeRef, isOver } = useDroppable({ id })
  return <div ref={setNodeRef} role="group" aria-label={label} onClick={(e) => { if (armed && !(e.target as HTMLElement).closest('button[aria-pressed]')) onPlace() }} className={cx('rounded-[10px] border border-dashed transition-colors', isOver ? 'border-primary-ink bg-primary-soft' : armed ? 'border-primary-ink/60' : 'border-line2', className)}>{children}</div>
}

function Place({ q, value, onChange, locked, correct }: P) {
  const b = q.body, single = b.mode !== 'classify'
  const map: Record<string, string> = value?.map ?? {}
  const [pick, setPick] = useState<string | null>(null)
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }), useSensor(KeyboardSensor))
  const put = (item: string, target: string | null) => {
    const m = { ...map }
    delete m[item]
    if (target && target !== 'pool') { if (single) for (const k of Object.keys(m)) if (m[k] === target) delete m[k]; m[item] = target }
    onChange({ map: m }); setPick(null)
  }
  const end = (e: DragEndEvent) => { if (e.over) put(String(e.active.id), String(e.over.id)) }
  const tone = (i: string) => (correct ? (correct.map[i] === map[i] ? 'ok' : 'err') : undefined)
  const name = (id: string) => b.targets.find((t: any) => t.id === id)?.text
  const chip = (i: any) => <div key={i.id}><Chip id={i.id} text={i.text} locked={locked} picked={pick === i.id} onPick={() => setPick(pick === i.id ? null : i.id)} tone={tone(i.id)} />{correct && tone(i.id) === 'err' && <div className="mt-0.5 text-xs text-ok">Correct: {name(correct.map[i.id])}</div>}</div>
  const pool = b.items.filter((i: any) => !map[i.id])
  return <DndContext sensors={sensors} collisionDetection={coll} onDragEnd={end}>
    <p className="mb-3 text-[13px] text-muted">Drag each item, or select it and then choose a target. Keyboard: Tab to an item, Enter to select it, then Tab to a target’s “Place here” button.</p>
    <div className="grid gap-5 lg:grid-cols-[minmax(220px,2fr)_3fr]">
      <Zone id="pool" label="Unplaced items" onPlace={() => pick && put(pick, null)} armed={!!pick && !!map[pick!]} className="flex min-h-20 flex-wrap content-start gap-2 p-3">{pool.map(chip)}{!pool.length && <span className="p-2 text-sm text-muted">Every item is placed.</span>}</Zone>
      <div className={cx('grid gap-3', !single && 'sm:grid-cols-2')}>{b.targets.map((t: any) => {
        const inside = b.items.filter((i: any) => map[i.id] === t.id)
        return <Zone key={t.id} id={t.id} label={`Target ${t.text}`} onPlace={() => pick && put(pick, t.id)} armed={!!pick} className={cx('p-3', single ? 'flex min-h-14 flex-wrap items-center justify-between gap-3' : 'min-h-24')}>
          <div className={cx('text-sm font-medium', !single && 'mb-2')}>{t.text}</div><div className="flex flex-wrap items-center gap-2">{inside.map(chip)}{pick && map[pick] !== t.id && <Button size="sm" variant="outline" onClick={() => put(pick, t.id)} aria-label={`Place in ${t.text}`}>Place here</Button>}</div></Zone>
      })}</div></div>
    {!locked && Object.keys(map).length > 0 && <Button size="sm" variant="ghost" className="mt-3" onClick={() => onChange({ map: {} })}><RotateCcw size={14} />Clear</Button>}
  </DndContext>
}

/** Labels are dragged onto port positions drawn on the topology. */
function Label({ q, value, onChange, locked, correct }: P) {
  const b = q.body
  const map: Record<string, string> = value?.map ?? {}
  const [pick, setPick] = useState<string | null>(null)
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 6 } }), useSensor(KeyboardSensor))
  const put = (spot: string, label: string | null) => { const m = { ...map }; if (label) m[spot] = label; else delete m[spot]; onChange({ map: m }) }
  const name = (id: string) => b.targets.find((t: any) => t.id === id)?.text
  const spots = b.items.map((i: any) => ({ id: i.id, x: b.spots[i.id][0], y: b.spots[i.id][1], content: <SpotZone key={i.id} id={i.id} text={i.text} label={map[i.id] ? name(map[i.id]) : undefined} armed={!!pick} bad={correct ? correct.map[i.id] !== map[i.id] : undefined} right={correct ? name(correct.map[i.id]) : undefined} onClick={() => !locked && (pick ? put(i.id, pick) : map[i.id] && put(i.id, null))} /> }))
  return <DndContext sensors={sensors} collisionDetection={pointerWithin} onDragEnd={(e) => { if (e.over) put(String(e.over.id), String(e.active.id)) }}>
    <p className="mb-3 text-[13px] text-muted">Drag a role onto each marked port, or select a role and then the port. Select a placed port without a role selected to clear it.</p>
    <div className="mb-3 flex flex-wrap gap-2">{b.targets.map((t: any) => <Chip key={t.id} id={t.id} text={t.text} locked={locked} picked={pick === t.id} onPick={() => setPick(pick === t.id ? null : t.id)} />)}</div>
    <Topology topo={b.topo} height={470} spots={spots} label="Topology with port positions" />
  </DndContext>
}
function SpotZone({ id, text, label, armed, onClick, bad, right }: { id: string; text: string; label?: string; armed: boolean; onClick: () => void; bad?: boolean; right?: string }) {
  const { setNodeRef, isOver } = useDroppable({ id })
  const abbr: Record<string, string> = { 'Root port': 'Root', Designated: 'Desg', 'Non-designated': 'Non-D' }
  return <button ref={setNodeRef} onClick={onClick} aria-label={`${text}: ${label ?? 'empty'}`} style={{ pointerEvents: 'all' }} className={cx('min-w-14 rounded-md border px-1.5 py-1 text-[10px] leading-tight font-semibold shadow', bad === undefined ? (label ? 'border-primary bg-primary text-white' : isOver || armed ? 'border-primary-ink bg-primary-soft text-ink' : 'border-dashed border-line2 bg-surface text-muted') : bad ? 'border-err bg-err-soft text-ink' : 'border-ok bg-ok-soft text-ink')}><span className="block font-mono font-normal opacity-80">{text}</span>{label ? (abbr[label] ?? label) : '?'}{bad && right ? ` → ${abbr[right] ?? right}` : ''}</button>
}

function Row({ id, text, i, n, move, locked, tone, right }: { id: string; text: string; i: number; n: number; move: (d: number) => void; locked?: boolean; tone?: string; right?: string }) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({ id, disabled: locked })
  return <li ref={setNodeRef} style={{ transform: CSS.Translate.toString(transform), transition }} className={cx('flex items-center gap-3 rounded-[10px] border bg-raised px-3 py-2.5', isDragging && 'relative z-10 shadow-xl', tone === 'ok' ? 'border-ok bg-ok-soft' : tone === 'err' ? 'border-err bg-err-soft' : 'border-line')}>
    <span className="tnum grid size-7 shrink-0 place-items-center rounded-md bg-inset text-sm font-semibold">{i + 1}</span><span className="min-w-0 flex-1 text-[15px]">{text}{right && <span className="block text-xs text-ok">Correct here: {right}</span>}</span>
    {!locked && <><Button size="sm" variant="ghost" aria-label={`Move ${text} up`} disabled={i === 0} onClick={() => move(-1)}><ArrowUp size={15} /></Button><Button size="sm" variant="ghost" aria-label={`Move ${text} down`} disabled={i === n - 1} onClick={() => move(1)}><ArrowDown size={15} /></Button><button {...attributes} {...listeners} aria-label={`Drag ${text}`} style={{ touchAction: 'none' }} className="cursor-grab p-1.5 text-muted"><GripVertical size={16} /></button></>}
  </li>
}
function Order({ q, value, onChange, locked, correct }: P) {
  const ids: string[] = value?.order?.length ? value.order : q.body.items.map((i: any) => i.id)
  const name = (id: string) => q.body.items.find((x: any) => x.id === id).text
  const sensors = useSensors(useSensor(PointerSensor, { activationConstraint: { distance: 5 } }), useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }))
  return <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={({ active, over }) => { if (over && active.id !== over.id) onChange({ order: arrayMove(ids, ids.indexOf(String(active.id)), ids.indexOf(String(over.id))) }) }}>
    <p className="mb-3 text-[13px] text-muted">Put the steps in order, first at the top. Use the arrows or drag the handle. {!value?.order?.length && !locked && 'Move any step to record an answer.'}</p>
    <SortableContext items={ids} strategy={verticalListSortingStrategy}><ol className="space-y-2">{ids.map((id, i) => <Row key={id} id={id} text={name(id)} i={i} n={ids.length} locked={locked} tone={correct ? (correct.order[i] === id ? 'ok' : 'err') : undefined} right={correct && correct.order[i] !== id ? name(correct.order[i]) : undefined} move={(d) => onChange({ order: arrayMove(ids, i, i + d) })} />)}</ol></SortableContext>
    {!locked && !value?.order?.length && <Button size="sm" variant="outline" className="mt-3" onClick={() => onChange({ order: ids })}>Use this order as my answer</Button>}
  </DndContext>
}
export default function Dnd(p: P) { return p.q.body.mode === 'order' ? <Order {...p} /> : p.q.body.spots ? <Label {...p} /> : <Place {...p} /> }
