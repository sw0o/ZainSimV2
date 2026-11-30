import { useQuery } from '@tanstack/react-query'
import { BookOpen, Check, ChevronLeft, ChevronRight, Play, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router'
import Exhibits from '../components/Exhibit'
import Choice from '../components/questions/Choice'
import Dnd from '../components/questions/Dnd'
import Dropdown from '../components/questions/Dropdown'
import Topology from '../components/Topology'
import { Badge, Button, Card, cx, ErrorState, Loading, Notice, Rich, Stat } from '../components/ui'
import { api } from '../lib/api'
import { usePageTitle } from '../lib/a11y'
import { clock, describe, eventName, pages, TYPE } from '../lib/format'

function detail(q: any, e: any) {
  const p = e.payload ?? {}
  if (['first_answer', 'answer_changed'].includes(e.type)) return describe(q, p.value)
  if (e.type === 'confidence_submitted') return `${p.value} of 5`
  if (e.type === 'cli_command') return `${p.device}: ${p.line}`
  if (e.type === 'lab_checked') return `${Math.round(p.score * 100)}%`
  if (e.type === 'answer_submitted' && p.auto) return 'Submitted automatically at the deadline'
  return ''
}
export default function Review() {
  const { id = '', pos = '1' } = useParams(), nav = useNavigate(), n = Number(pos)
  const d = useQuery({ queryKey: ['review', id, pos], queryFn: () => api(`/attempts/${id}/review/${pos}`) })
  const [step, setStep] = useState<number | null>(null)
  usePageTitle(`Review question ${pos}`)
  useEffect(() => setStep(null), [id, pos])
  const N = d.data?.events.length ?? 0
  useEffect(() => { if (step == null || step >= N - 1) return; const t = setTimeout(() => setStep((s) => (s ?? 0) + 1), 900); return () => clearTimeout(t) }, [step, N])
  if (d.isPending) return <Loading />
  if (d.isError) return <ErrorState error={d.error} retry={() => d.refetch()} />
  const r = d.data, q = r.question, t0 = r.timing.first_open_at ?? r.events[0]?.at
  const practical = ['config', 'troubleshoot', 'lab'].includes(q.type), ev = r.lab?.evidence ?? r.detail.evidence
  let shown = r.answer
  if (step != null) { shown = null; for (const e of r.events.slice(0, step + 1)) if (['first_answer', 'answer_changed', 'answer_cleared'].includes(e.type)) shown = e.payload.value }
  const body = { q, value: shown, onChange: () => {}, locked: true }
  const correct = step == null ? r.key : undefined
  return <>
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3"><Link to={`/results/${id}`} className="text-sm text-primary-ink hover:underline">Back to results</Link><div className="flex items-center gap-2"><Button size="sm" variant="subtle" disabled={n <= 1} onClick={() => nav(`/review/${id}/${n - 1}`)}><ChevronLeft size={15} />Previous</Button><span className="tnum text-sm text-muted">{n} of {r.n}</span><Button size="sm" variant="subtle" disabled={n >= r.n} onClick={() => nav(`/review/${id}/${n + 1}`)}>Next<ChevronRight size={15} /></Button></div></div>
    <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">
      <div className="min-w-0 space-y-5">
        <Card><div className="mb-3 flex flex-wrap gap-2"><Badge tone="info">{TYPE[q.type]}</Badge><Badge><span className="capitalize">{q.difficulty}</span></Badge><Badge>{q.official ? `Objective ${q.objective}` : 'Supplemental'}</Badge>{r.timing.assisted && <Badge tone="warn">Assisted</Badge>}</div><h1 className="text-[18px] leading-7 font-medium"><Rich text={q.stem} /></h1>
          {q.exhibits.length > 0 && <div className="mt-5"><Exhibits list={q.exhibits} /></div>}
          <div className="mt-5">{step != null && <p className="mb-2 text-sm text-primary-ink">Replay: the answer as it was at step {step + 1}.</p>}
            {q.body.options ? <Choice {...body} correct={correct?.correct} /> : q.type === 'dnd' ? <Dnd {...body} correct={correct} /> : q.type === 'dropdown' ? <Dropdown {...body} correct={correct?.blanks} /> : <Topology topo={q.body.topology} height={320} />}</div></Card>
        <Card title="Explanation"><p className="text-[15px] leading-7 text-ink2"><Rich text={r.explanation} /></p><p className="mt-3 flex items-center gap-2 text-sm text-muted"><BookOpen size={16} />Jeremy's IT Lab notes, pages {pages(r.pages)}. Skills: {r.skills.join(', ')}.</p>{r.errors.length > 0 && <div className="mt-4"><Notice tone="warn"><strong>Inferred.</strong> The chosen option is consistent with {r.errors.join(' and ')}.</Notice></div>}</Card>
        {practical && <Card title="Validation evidence"><p className="mb-3 text-[13px] text-muted">{r.lab ? `Provider: ${r.lab.provider}. ${r.lab.authentic ? 'Authentic network OS.' : 'Training simulation, not Cisco IOS.'}` : 'The lab was not opened.'}</p>
          {ev?.parts && <div className="mb-4 grid grid-cols-2 gap-4 sm:grid-cols-4">{Object.entries(ev.parts).map(([k, v]) => <Stat key={k} label={`${k} (${Math.round(r.detail.rubric[k] * 100)}%)`} value={Math.round((v as number) * 100) + '%'} />)}</div>}
          <ul className="divide-y divide-line text-sm">{ev?.checks?.map((c: any) => <li key={c.id} className="flex gap-3 py-2"><span className={cx('mt-0.5', c.passed ? 'text-ok' : 'text-err')}>{c.passed ? <Check size={16} aria-label="Passed" /> : <X size={16} aria-label="Failed" />}</span><div className="min-w-0"><div>{c.desc}{c.preserve && <span className="text-muted"> (must keep working)</span>}</div><div className="font-mono text-xs break-words text-muted">{c.evidence}</div></div></li>)}{ev?.verify?.map((c: any, i: number) => <li key={i} className="flex gap-3 py-2"><span className={c.passed ? 'text-ok' : 'text-err'}>{c.passed ? <Check size={16} /> : <X size={16} />}</span><div>Verification: {c.desc}<div className="font-mono text-xs text-muted">{c.evidence}</div></div></li>)}</ul>
          {q.type === 'troubleshoot' && <p className="mt-4 text-sm"><strong>Root cause:</strong> {r.key.cause_text}. <span className="text-muted">You selected: {describe(q, r.answer)}</span></p>}
          {q.type === 'lab' && <table className="mt-4 w-full text-sm"><thead><tr className="text-left text-muted"><th className="pb-1 font-medium">Documentation</th><th className="font-medium">Your entry</th><th className="font-medium">Expected</th></tr></thead><tbody>{q.body.doc_fields.map((f: any) => <tr key={f.id} className="border-t border-line"><td className="py-1.5 pr-3">{f.label}</td><td className={ev?.doc?.find((x: any) => x.id === f.id)?.passed ? 'text-ok' : 'text-err'}>{r.answer?.doc?.[f.id] || 'blank'}</td><td className="text-ink2">{r.key.doc[f.id][0]}</td></tr>)}</tbody></table>}
          <details className="mt-4"><summary className="cursor-pointer text-sm font-medium">Reference solution</summary><pre className="scroll mt-2 overflow-auto rounded-[10px] border border-line bg-inset p-3 font-mono text-[12.5px] leading-5">{r.key.reference?.map(([dev, lines]: any) => `${dev}\n${lines.map((l: string) => '  ' + l).join('\n')}`).join('\n\n')}</pre><p className="mt-1 text-xs text-muted">One valid solution. Other configurations that produce the same state receive full marks.</p></details>
          {r.lab?.log?.length > 0 && <details className="mt-3"><summary className="cursor-pointer text-sm font-medium">Command log ({r.lab.log.length})</summary><pre className="scroll mt-2 max-h-80 overflow-auto rounded-[10px] border border-line bg-inset p-3 font-mono text-xs leading-5">{r.lab.log.map((l: any) => `${l.device}${l.changed ? ' *' : '  '} ${l.line}`).join('\n')}</pre><p className="mt-1 text-xs text-muted">An asterisk marks commands that changed the configuration.</p></details>}</Card>}
      </div>
      <div className="space-y-5">
        <Card><div className="grid grid-cols-2 gap-5"><Stat label="Result" value={r.correct ? 'Correct' : r.score > 0 ? `${Math.round(r.score * 100)}%` : r.answered ? 'Incorrect' : 'Unanswered'} tone={r.correct ? 'ok' : r.score > 0 ? 'warn' : 'err'} /><Stat label="Active time" value={Math.round(r.timing.active_ms / 1000) + ' s'} sub={`Expected ${r.timing.est_seconds} s`} /><Stat label="Answer changes" value={r.timing.changes} sub={r.first_correct == null ? undefined : `First answer ${r.first_correct ? 'correct' : 'incorrect'}`} /><Stat label="Visits" value={r.timing.visits} sub={r.timing.confidence ? `Confidence ${r.timing.confidence} of 5` : 'No confidence given'} /></div><p className="mt-4 border-t border-line pt-3 text-[13px] text-muted">{r.verification.method === 'author-reviewed' ? 'Conceptual item, reviewed by its author only.' : r.verification.detail}</p></Card>
        <Card title="Interaction timeline" action={N > 0 && <Button size="sm" variant="subtle" onClick={() => setStep(step == null ? 0 : null)}>{step == null ? <><Play size={13} />Replay</> : 'Stop replay'}</Button>}>{N ? <ol className="relative space-y-0 border-l border-line pl-5">{r.events.map((e: any, i: number) => <li key={e.seq} className={cx('relative py-1.5 transition-opacity', step != null && i > step && 'opacity-25')}><span className={cx('absolute top-[13px] -left-[25px] size-2.5 rounded-full border-2 border-surface', step === i ? 'bg-primary-ink' : e.type.includes('answer') ? 'bg-primary' : 'bg-line2')} /><div className="flex gap-3 text-sm"><span className="tnum w-12 shrink-0 font-mono text-[13px] text-muted">{clock(e.at - t0)}</span><div className="min-w-0"><span className="font-medium">{eventName(e.type)}</span><div className="text-[13px] break-words text-ink2">{detail(q, e)}</div></div></div></li>)}<li className="relative py-1.5 text-sm"><span className="absolute top-[13px] -left-[25px] size-2.5 rounded-full border-2 border-surface bg-teal" /><span className="font-medium">Result: {r.correct ? 'correct' : r.score > 0 ? 'partly correct' : 'incorrect'}</span></li></ol> : <p className="text-sm text-muted">This question was never opened.</p>}<p className="mt-3 text-xs text-muted">Times are elapsed times on the server clock from the first opening. ZainSim records actions, not thoughts.</p></Card>
      </div></div>
  </>
}
