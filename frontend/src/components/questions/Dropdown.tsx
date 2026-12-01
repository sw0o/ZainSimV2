import { Fragment } from 'react'
import { cx } from '../ui'

export default function Dropdown({ q, value, onChange, locked, correct }: { q: any; value: any; onChange: (v: any) => void; locked?: boolean; correct?: Record<string, string> }) {
  const bl = value?.blanks ?? {}
  return <div className={cx('scroll overflow-x-auto rounded-[10px] border border-line bg-inset p-5 leading-[2.7]', q.body.code ? 'font-mono text-[14px]' : 'text-[15px]')}>{q.body.template.split('\n').map((ln: string, i: number) => <div key={i} className="whitespace-nowrap">{ln.split(/(\{\{\w+\}\})/).map((p, j) => {
    const m = p.match(/^\{\{(\w+)\}\}$/)
    if (!m) return <Fragment key={j}>{p}</Fragment>
    const k = m[1], ok = correct && correct[k].toLowerCase() === (bl[k] ?? '').toLowerCase()
    return <span key={j} className="inline-flex flex-col align-middle"><select aria-label={`Blank ${k}`} aria-description={`In line ${i + 1}: ${ln.replace(/\{\{(\w+)\}\}/g, (_x, b) => (b === k ? 'this blank' : 'blank ' + b))}`} value={bl[k] ?? ''} disabled={locked} onChange={(e) => onChange({ blanks: { ...bl, [k]: e.target.value } })} className={cx('mx-1 h-9 rounded-lg border bg-surface px-2.5 font-mono text-[13.5px] text-ink', correct ? (ok ? 'border-ok' : 'border-err') : bl[k] ? 'border-primary' : 'border-line2')}><option value="">Select…</option>{q.body.blanks[k].map((o: string) => <option key={o} value={o}>{o}</option>)}</select>{correct && <span className={cx('mx-1 -mt-1 text-xs leading-5 text-ok', ok && 'sr-only')}><span className="sr-only">{ok ? `Blank ${k} correct.` : `Blank ${k} incorrect. Correct answer: `}</span>{!ok && correct[k]}</span>}</span>
  })}</div>)}</div>
}
