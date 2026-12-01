import { useQuery } from '@tanstack/react-query'
import { Download, Printer } from 'lucide-react'
import { Domains, Progress } from '../components/charts'
import { Head } from '../components/Layout'
import { Badge, Button, Card, ErrorState, Loading, Stat } from '../components/ui'
import { api } from '../lib/api'
import { date, dur, LABEL_TONE, pct, plural } from '../lib/format'
import { useGoal } from '../lib/study'

// Print rules live with the page that needs them: hide the app chrome and let the page flow.
// Paper is white, so print always uses the light theme tokens.
const PRINT = `@media print {
  :root:root { --bg: #fff; --surface: #fff; --raised: #F7F9FD; --inset: #EEF2F8; --line: #DCE4F0; --line2: #BAC8DD; --ink: #0B1730; --ink2: #33435F; --muted: #55657F;
    --primary-ink: #1D4ED8; --primary-soft: #E6EEFE; --ok: #15803D; --warn: #B45309; --err: #DC2626; --ok-soft: #E7F6EC; --warn-soft: #FDF3E1; --err-soft: #FDECEC;
    --s1: #2563EB; --s2: #C2410C; --grid: #E6ECF5; color-scheme: light; }
  aside, .no-print { display: none !important; }
  html, body, #root, main { height: auto !important; overflow: visible !important; background: #fff !important; }
  main > div { max-width: none !important; padding: 0 !important; }
  .card { break-inside: avoid; box-shadow: none !important; }
  .print-break { break-before: page; }
}`

export default function Report() {
  const [goal] = useGoal()
  const d = useQuery({ queryKey: ['study-report', goal], queryFn: () => api(`/study/report?goal=${goal}`) })
  if (d.isPending) return <Loading />
  if (d.isError) return <ErrorState error={d.error} retry={() => d.refetch()} />
  const x = d.data, trials = x.attempts.filter((a: any) => a.kind === 'trial'), ind = trials.filter((a: any) => a.independent)
  const best = Math.max(0, ...trials.map((a: any) => a.technical ?? 0)), last = ind[ind.length - 1]
  const seen = x.skills.filter((s: any) => s.observations), mastered = seen.filter((s: any) => s.labels.includes('Mastered')).length
  return <>
    <style>{PRINT}</style>
    <Head title="Progress report" sub={<>{x.user.display_name} (@{x.user.username}). Generated {date(x.generated_at)}. ZainSim {x.version}, scoring {x.scoring_version}. Assessment 1, Jeremy's IT Lab notes pages 1 to 204.</>}>
      <div className="no-print flex flex-wrap gap-2"><a href="/api/study/export/attempts.csv"><Button variant="outline" size="sm"><Download size={14} />Attempts CSV</Button></a><a href="/api/study/export/skills.csv"><Button variant="outline" size="sm"><Download size={14} />Skills CSV</Button></a><Button size="sm" onClick={() => window.print()}><Printer size={14} />Print or save as PDF</Button></div>
    </Head>
    <div className="grid grid-cols-2 gap-5 lg:grid-cols-4">
      <Card><Stat label="Latest independent technical" value={last ? pct(last.technical, 1) : 'n/a'} sub={last ? `${last.title}, practical ${pct(last.practical, 1)}` : 'No independent trial yet'} /></Card>
      <Card><Stat label="Best technical score" value={trials.length ? pct(best, 1) : 'n/a'} sub={`${trials.length} trial attempt${trials.length === 1 ? '' : 's'}, ${x.attempts.length - trials.length} retest or review`} /></Card>
      <Card><Stat label="Skills mastered" value={`${mastered} / ${x.skills.length}`} sub={`${seen.length} skills with evidence`} /></Card>
      <Card><Stat label="Study" value={dur(x.study_seconds)} sub={`Streak ${x.activity.streak.current} ${plural(x.activity.streak.current, 'day')}, best ${x.activity.streak.best}, ${x.activity.streak.study_days} study ${plural(x.activity.streak.study_days, 'day')}`} /></Card>
    </div>
    <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2 [&>*]:min-w-0">
      <Card title="Score by attempt">{x.personal.points.length ? <><Progress points={x.personal.points} /><p className="mt-2 text-xs text-muted">{x.personal.note}{x.personal.progress != null && ` Change from first to latest independent trial: ${x.personal.progress > 0 ? '+' : ''}${x.personal.progress} points.`}</p></> : <p className="text-sm text-muted">No completed trial yet.</p>}</Card>
      <Card title="Mastery by domain"><Domains data={x.domains} /></Card>
    </div>
    <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-2 [&>*]:min-w-0">
      <Card title="Readiness"><p className="text-sm font-medium">{x.cross_trial.validated ? 'Validated across two independent trials.' : 'Not validated yet.'}</p>{x.cross_trial.reasons.map((r: string) => <p key={r} className="mt-1 text-sm text-muted">{r}</p>)}
        <p className="mt-3 text-xs text-muted">ZainSim thresholds are internal standards, not Cisco passing scores. Questions are AI-authored and not yet validated by an independent expert.</p></Card>
      <Card title="Spaced review"><dl className="tnum grid grid-cols-2 gap-3 text-sm">{[['Due now', x.deck.due], ['Scheduled', x.deck.scheduled], ['Retired', x.deck.retired], ['Ever missed', x.deck.tracked]].map(([k, v]) => <div key={k}><dt className="text-xs text-muted">{k}</dt><dd className="text-lg font-semibold">{v}</dd></div>)}</dl>
        {x.personal.repeated_errors.length > 0 && <><h3 className="mt-4 mb-1 text-sm font-medium">Errors repeated across trials</h3><ul className="list-disc pl-5 text-sm text-ink2">{x.personal.repeated_errors.map((e: any) => <li key={e.tag}>{e.text} ({e.attempts} trials)</li>)}</ul></>}</Card>
    </div>
    <Card className="mt-5 print-break" title="Weakest skills">{x.weak.length ? <table className="w-full text-sm"><thead><tr className="text-left text-muted"><th className="pb-2 font-medium">Skill</th><th className="pb-2 font-medium">Pages</th><th className="pb-2 font-medium">Label</th><th className="pb-2 text-right font-medium">Mastery</th><th className="pb-2 text-right font-medium">Obs.</th></tr></thead><tbody>{x.weak.map((s: any) => <tr key={s.code} className="border-t border-line"><td className="py-2">{s.name}</td><td className="text-ink2">{s.pages}</td><td><Badge tone={LABEL_TONE[s.labels[0]]}>{s.labels[0]}</Badge></td><td className="tnum text-right">{pct(100 * s.adjusted)}</td><td className="tnum text-right">{s.observations}</td></tr>)}</tbody></table> : <p className="text-sm text-muted">No skill has enough evidence (three independent observations) to be called weak.</p>}</Card>
    <Card className="mt-5" title="All attempts">{x.attempts.length ? <div className="scroll overflow-x-auto"><table className="w-full min-w-[640px] text-sm"><thead><tr className="text-left text-muted"><th className="pb-2 font-medium">Attempt</th><th className="pb-2 font-medium">Finished</th><th className="pb-2 text-right font-medium">Technical</th><th className="pb-2 text-right font-medium">Practical</th><th className="pb-2 text-right font-medium">Completed</th><th className="pb-2 text-right font-medium">Active</th></tr></thead><tbody>{[...x.attempts].reverse().map((h: any) => <tr key={h.id} className="border-t border-line"><td className="py-2"><span className="font-medium">{h.title}</span> <span className="text-muted">{h.mode === 'exam' ? 'Exam' : 'Try'}</span>{!h.independent && <span className="text-muted">, {h.independence_reason.toLowerCase()}</span>}</td><td className="text-ink2">{date(h.submitted_at)}</td><td className="tnum text-right">{pct(h.technical, 1)}</td><td className="tnum text-right">{pct(h.practical, 1)}</td><td className="tnum text-right">{pct(h.completion)}</td><td className="tnum text-right">{dur(h.active_seconds)}</td></tr>)}</tbody></table></div> : <p className="text-sm text-muted">No completed attempts.</p>}</Card>
  </>
}
