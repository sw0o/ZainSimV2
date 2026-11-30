import { useQuery } from '@tanstack/react-query'
import { ArrowRight, Clock, Play, Target, TrendingUp } from 'lucide-react'
import { Link, useNavigate } from 'react-router'
import { Domains } from '../components/charts'
import { Head } from '../components/Layout'
import { Badge, Bar, Button, Card, Empty, ErrorState, Loading, Stat } from '../components/ui'
import { api } from '../lib/api'
import { clock, date, dur, LABEL_TONE, pct } from '../lib/format'
import { useMe } from '../lib/session'

export default function Dashboard() {
  const me = useMe(), nav = useNavigate()
  const d = useQuery({ queryKey: ['dashboard'], queryFn: () => api('/dashboard') })
  if (d.isPending) return <Loading />
  if (d.isError) return <ErrorState error={d.error} retry={() => d.refetch()} />
  const x = d.data, last = x.history[0], best = Math.max(...x.history.map((h: any) => h.technical ?? 0), 0)
  return <>
    <Head title={`Welcome, ${me.data?.display_name}`} sub="Assessment 1 covers Jeremy's IT Lab notes, pages 1 to 204."><Button onClick={() => nav('/assessments')}>Go to assessments<ArrowRight size={16} /></Button></Head>
    {x.open.map((a: any) => <div key={a.id} className="card rise mb-5 flex flex-wrap items-center gap-4 border-primary/50 bg-primary-soft p-5"><div className="grid size-11 place-items-center rounded-xl bg-primary text-white"><Play size={20} /></div><div className="min-w-0 flex-1"><div className="font-semibold">{a.title} is in progress</div><div className="text-sm text-ink2">{a.mode === 'exam' ? `Exam Mode, ${clock(Math.max(0, a.deadline_at - Date.now() / 1000))} left. The clock keeps running.` : a.status === 'paused' ? 'Try Mode, paused' : 'Try Mode, session clock running'}</div></div><Button onClick={() => nav(`/attempt/${a.id}`)}>Resume at question {a.current_pos}</Button></div>)}
    <div className="cascade grid grid-cols-2 gap-5 lg:grid-cols-4">
      <Card><Stat label="Latest technical score" value={last ? pct(last.technical, 1) : 'None yet'} sub={last ? last.title : 'Complete a trial to see it'} /></Card>
      <Card><Stat label="Latest practical score" value={last ? pct(last.practical, 1) : 'None yet'} sub={best ? `Best technical ${pct(best, 1)}` : undefined} /></Card>
      <Card><Stat label="Active study time" value={dur(x.study_seconds)} sub={`${x.history.length} completed attempt${x.history.length === 1 ? '' : 's'}`} /></Card>
      <Card><Stat label="Trial tasks" value={`${x.bank.tasks}`} sub={`${x.bank.by_code} checked by code, ${x.bank.tasks - x.bank.by_code} author-reviewed`} /></Card></div>
    <div className="mt-5 grid gap-5 lg:grid-cols-[1.25fr_1fr]">
      <Card title="Mastery by domain" action={<Link to="/skills" className="text-sm text-primary-ink hover:underline">All skills</Link>}>{x.domains.some((r: any) => r.n) ? <Domains data={x.domains} /> : <Empty icon={<TrendingUp size={28} />} title="No evidence yet">Finish a trial. Mastery is calculated from independent, unassisted answers only.</Empty>}</Card>
      <div className="space-y-5">
        <Card title="Weak areas">{x.weak.length ? <ul className="space-y-4">{x.weak.map((s: any) => <li key={s.code}><div className="mb-1.5 flex items-center justify-between gap-3"><Link to={`/skills?skill=${s.code}`} className="truncate text-sm font-medium hover:underline">{s.name}</Link><Badge tone={LABEL_TONE[s.labels[0]]}>{s.labels[0]}</Badge></div><Bar value={100 * s.adjusted} /><div className="mt-1 text-xs text-muted">{s.observations} observations, pages {s.pages}</div></li>)}</ul> : <p className="text-sm text-muted">No skill has enough evidence to be called weak. At least three independent observations are needed.</p>}</Card>
        <Card title="Cross-trial validation" action={<Link to="/benchmarks" className="text-sm text-primary-ink hover:underline">Benchmarks</Link>}><div className="flex gap-3"><Target size={20} className={x.cross_trial.validated ? 'text-ok' : 'text-muted'} /><div className="text-sm"><p className="font-medium">{x.cross_trial.validated ? 'Validated across two trials' : 'Not validated yet'}</p>{x.cross_trial.reasons.map((r: string) => <p key={r} className="mt-1 text-muted">{r}</p>)}</div></div></Card></div></div>
    <Card className="mt-5" title="Attempt history">{x.history.length ? <div className="scroll overflow-x-auto"><table className="w-full min-w-[720px] text-sm"><thead><tr className="text-left text-muted"><th className="pb-2 font-medium">Attempt</th><th className="pb-2 font-medium">Finished</th><th className="pb-2 text-right font-medium">Technical</th><th className="pb-2 text-right font-medium">Practical</th><th className="pb-2 text-right font-medium">Completed</th><th className="pb-2 text-right font-medium">Active time</th><th /></tr></thead><tbody>{x.history.map((h: any) => <tr key={h.id} className="border-t border-line"><td className="py-2.5"><span className="font-medium">{h.title}</span> <span className="text-muted">{h.mode === 'exam' ? 'Exam' : 'Try'}</span> {!h.independent && <Badge>{h.assisted ? 'Assisted' : h.kind === 'retest' ? 'Retest' : 'Repeat'}</Badge>}</td><td className="text-ink2">{date(h.submitted_at)}</td><td className="tnum text-right">{pct(h.technical, 1)}</td><td className="tnum text-right">{pct(h.practical, 1)}</td><td className="tnum text-right">{pct(h.completion)}</td><td className="tnum text-right">{dur(h.active_seconds)}</td><td className="text-right"><Link className="text-primary-ink hover:underline" to={`/results/${h.id}`}>Results</Link></td></tr>)}</tbody></table></div> : <Empty icon={<Clock size={28} />} title="No completed attempts">Your results will be listed here.</Empty>}</Card>
  </>
}
