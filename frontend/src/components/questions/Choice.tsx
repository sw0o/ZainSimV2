import { Check, X } from 'lucide-react'
import { cx, Rich } from '../ui'

export default function Choice({ q, value, onChange, locked, correct }: { q: any; value: any; onChange: (v: any) => void; locked?: boolean; correct?: string[] }) {
  const sel: string[] = value?.selected ?? []
  const n = q.body.select, multi = n > 1
  const toggle = (id: string) => {
    if (locked) return
    if (!multi) return onChange({ selected: [id] })
    onChange({ selected: sel.includes(id) ? sel.filter((x) => x !== id) : sel.length < n ? [...sel, id] : [...sel.slice(1), id] })
  }
  return <fieldset><legend className="mb-2.5 text-[13px] text-muted" aria-live="polite">{multi ? `Select ${n}. ${sel.length} of ${n} selected.` : 'Select one.'}</legend><div className="space-y-2.5">{q.body.options.map((o: any, i: number) => {
    const on = sel.includes(o.id), right = correct?.includes(o.id)
    return <label key={o.id} className={cx('press flex items-start gap-3.5 rounded-[12px] border px-4 py-3', locked ? 'cursor-default' : 'cursor-pointer hover:border-line2', correct ? (right ? 'border-ok/60 bg-ok-soft' : on ? 'border-err/60 bg-err-soft' : 'border-line') : on ? 'border-primary bg-primary-soft' : 'border-line bg-raised')}>
      <input type={multi ? 'checkbox' : 'radio'} name={'q' + q.code} checked={on} disabled={locked} onChange={() => toggle(o.id)} className="peer sr-only" />
      <span aria-hidden className={cx('mt-px grid size-6 shrink-0 place-items-center border text-xs font-semibold peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-primary-ink', multi ? 'rounded-md' : 'rounded-full', 'transition-[background-color,border-color,color] duration-200', on ? 'border-primary bg-primary text-white' : 'border-line2 text-muted')}>{on ? <Check size={14} strokeWidth={3} className="pop" /> : String.fromCharCode(65 + i)}</span>
      <span className="min-w-0 flex-1 text-[15px] leading-6"><Rich text={o.text} /></span>{correct && (right ? <><Check size={18} aria-hidden className="text-ok" /><span className="sr-only">{on ? ' (correct, you selected it)' : ' (correct option)'}</span></> : on ? <><X size={18} aria-hidden className="text-err" /><span className="sr-only"> (your selection, incorrect)</span></> : null)}
    </label>
  })}</div></fieldset>
}
