import { Lightbulb } from 'lucide-react'
import { LABEL_TONE } from '../lib/format'
import { Badge, Bar, cx } from './ui'

const p = (v: number | null) => (v == null ? 'n/a' : Math.round(v * 100) + '%')
export function SkillCard({ s, compact, selected, onSelect }: { s: any; compact?: boolean; selected?: boolean; onSelect?: () => void }) {
  return <article className={cx('rounded-[12px] border p-4 transition-[background-color,border-color] duration-300', selected ? 'border-primary-ink bg-primary-soft' : 'border-line bg-raised')}>
    <header className="flex items-start justify-between gap-3"><div className="min-w-0"><h3 className="text-sm font-semibold">{s.name}</h3><p className="text-xs text-muted">{s.domain_name}, pages {s.pages}{s.official ? `, objective ${s.objective}` : ', supplemental'}</p></div>{onSelect && <label className="flex items-center gap-1.5 text-xs text-muted"><input type="checkbox" checked={selected} onChange={onSelect} className="accent-[var(--primary)]" aria-label={`Select ${s.name} for retest`} />Retest</label>}</header>
    <div className="mt-2 flex flex-wrap gap-1.5">{s.labels.map((l: string) => <Badge key={l} tone={LABEL_TONE[l]}>{l}</Badge>)}</div>
    <div className="mt-3"><Bar value={s.adjusted == null ? null : s.adjusted * 100} target={85} /></div>
    <dl className="tnum mt-3 grid grid-cols-4 gap-2 text-xs">{[['Observations', s.observations], ['Accuracy', p(s.accuracy)], ['Practical', p(s.practical)], ['Median time', s.median_seconds == null ? 'n/a' : Math.round(s.median_seconds) + ' s']].map(([k, v]) => <div key={k as string}><dt className="text-muted">{k}</dt><dd className="text-sm font-medium">{v}</dd></div>)}</dl>
    {!compact && <div className="mt-3 space-y-2 border-t border-line pt-3 text-[13px] text-ink2"><div><div className="mb-0.5 text-xs text-muted">Why these labels</div>{s.why.map((w: any) => <p key={w.label}><strong className="font-medium text-ink">{w.label}.</strong> {w.reason}</p>)}</div>{s.observed.length > 0 && <div><div className="mb-0.5 text-xs text-muted">Observed</div>{s.observed.map((o: string) => <p key={o}>{o}</p>)}</div>}</div>}
    {s.inferred.length > 0 && <div className="mt-2 text-[13px] text-ink2"><div className="text-xs text-muted">Inferred</div>{s.inferred.map((o: string) => <p key={o}>{o}</p>)}</div>}
    {s.excluded > 0 && !compact && <p className="mt-2 text-xs text-muted">{s.excluded} observation{s.excluded === 1 ? '' : 's'} not counted (assisted, repeated or unanswered).</p>}
    {s.advice && <p className="mt-2 flex gap-2 text-[13px] text-ink2"><Lightbulb size={15} className="mt-0.5 shrink-0 text-teal" />{s.advice}</p>}
  </article>
}
