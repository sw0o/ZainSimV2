import { useQuery } from '@tanstack/react-query'
import { Clock, FlaskConical, History, Lock, Pause, Play } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Head } from '../components/Layout'
import { Badge, Button, Card, ErrorState, Loading, Modal, Notice, Seg, useToast } from '../components/ui'
import { api } from '../lib/api'
import { date, dur, pct, TYPE } from '../lib/format'

export default function Assessments() {
  const nav = useNavigate(), toast = useToast()
  const d = useQuery({ queryKey: ['assessments'], queryFn: () => api('/assessments') })
  const [sel, setSel] = useState<{ t: any; mode: 'try' | 'exam' } | null>(null)
  const [policy, setPolicy] = useState<'free' | 'forward'>('free')
  const [busy, setBusy] = useState(false)
  if (d.isPending) return <Loading />
  if (d.isError) return <ErrorState error={d.error} retry={() => d.refetch()} />
  const start = async () => { setBusy(true); try { const a = await api('/attempts', { body: { trial_id: sel!.t.id, mode: sel!.mode, nav_policy: policy } }); nav(`/attempt/${a.id}`) } catch (e) { toast('err', (e as Error).message); setSel(null) } finally { setBusy(false) } }
  return <>
    <Head title="Assessments" sub={`${d.data.scope}. Three independent trials with the same blueprint and different tasks.`} />
    <div className="cascade space-y-5">{d.data.trials.map((t: any) => {
      const done = t.attempts.filter((a: any) => a.technical != null)
      return <article key={t.id} className="card lift overflow-hidden"><div className="grid gap-6 p-6 lg:grid-cols-[1.3fr_1fr_auto]">
        <div><div className="flex items-center gap-3"><h2 className="text-xl font-semibold tracking-tight">{t.title}</h2>{t.open ? <Badge tone="info">In progress</Badge> : done.length ? <Badge tone="ok">Completed</Badge> : <Badge>Not started</Badge>}</div>
          <p className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-sm text-muted"><span className="flex items-center gap-1.5"><Clock size={14} />{t.duration_s / 60} minutes</span><span>{t.questions} of {t.target} tasks</span><span>{t.difficulty.easy} easy, {t.difficulty.medium} medium, {t.difficulty.hard} hard</span></p>
          <ul className="mt-4 flex flex-wrap gap-1.5">{Object.entries(t.types).sort((a, b) => Object.keys(TYPE).indexOf(a[0]) - Object.keys(TYPE).indexOf(b[0])).map(([k, n]) => <li key={k} className="rounded-md bg-inset px-2 py-1 text-xs text-ink2">{n as number} {TYPE[k].toLowerCase()}</li>)}</ul></div>
        <div className="text-sm"><div className="mb-2 flex items-center gap-1.5 font-medium"><History size={15} className="text-muted" />Attempts</div>{t.attempts.length ? <ul className="space-y-1.5">{t.attempts.slice(0, 4).map((a: any) => <li key={a.id} className="flex justify-between gap-3"><span className="truncate text-ink2">{a.mode === 'exam' ? 'Exam' : 'Try'}, {date(a.started_at)}{a.assisted && ' (assisted)'}</span>{a.technical != null ? <Link to={`/results/${a.id}`} className="tnum shrink-0 text-primary-ink hover:underline">{pct(a.technical, 1)} / {pct(a.practical, 1)}</Link> : <span className="text-muted">open</span>}</li>)}</ul> : <p className="text-muted">No attempts yet.</p>}{t.best != null && <p className="mt-2 text-muted">Best technical score {pct(t.best, 1)}</p>}</div>
        <div className="flex flex-col justify-center gap-2 lg:w-48">{t.open ? <Button size="lg" onClick={() => nav(`/attempt/${t.open.id}`)}><Play size={16} />Resume {t.open.mode === 'exam' ? 'exam' : 'try'}</Button> : <><Button onClick={() => { setPolicy('free'); setSel({ t, mode: 'exam' }) }} disabled={!t.questions}><Lock size={15} />Exam Mode</Button><Button variant="outline" onClick={() => setSel({ t, mode: 'try' })} disabled={!t.questions}><Pause size={15} />Try Mode</Button></>}</div></div></article>
    })}</div>
    {d.data.retests.length > 0 && <Card className="mt-5" title="Retest sessions"><ul className="divide-y divide-line text-sm">{d.data.retests.map((a: any) => <li key={a.id} className="flex items-center justify-between gap-4 py-2.5"><span>{date(a.started_at)}, {a.n} items, {dur(a.duration_s)} expected</span>{a.technical != null ? <Link className="text-primary-ink hover:underline" to={`/results/${a.id}`}>{pct(a.technical, 1)}</Link> : <Link className="text-primary-ink hover:underline" to={`/attempt/${a.id}`}>Resume</Link>}</li>)}</ul></Card>}
    <div className="mt-5"><Notice>The 240-minute trial is an endurance assessment designed for ZainSim. It does not describe the length or the number of questions of Cisco's exam.</Notice></div>
    <Modal open={!!sel} onClose={() => setSel(null)} title={sel ? `${sel.t.title}: ${sel.mode === 'exam' ? 'Exam Mode' : 'Try Mode'}` : ''} footer={<><Button variant="ghost" onClick={() => setSel(null)}>Cancel</Button><Button onClick={start} loading={busy}>Start {sel?.mode === 'exam' ? 'exam' : 'session'}</Button></>}>
      {sel?.mode === 'exam' ? <div className="space-y-4 text-sm text-ink2"><ul className="list-disc space-y-1.5 pl-5 marker:text-muted"><li>The 240-minute deadline starts now and cannot be paused, also when this window is closed.</li><li>No hints, no checking and no feedback before submission.</li><li>The attempt is submitted automatically at the deadline.</li><li>The rules below cannot be changed after the start.</li></ul><div><div className="mb-1.5 font-medium text-ink">Navigation</div><Seg label="Navigation policy" value={policy} onChange={setPolicy} options={[{ value: 'free', label: 'Free navigation' }, { value: 'forward', label: 'Forward only' }]} /><p className="mt-2 text-muted">{policy === 'forward' ? 'Each answer is final when you continue. You cannot return to a question.' : 'You can move between questions and change answers until you submit.'}</p></div></div>
        : <div className="space-y-3 text-sm text-ink2"><ul className="list-disc space-y-1.5 pl-5 marker:text-muted"><li>Pause and resume at any time. Only session time counts.</li><li>Move freely, flag questions and mark Not Sure.</li><li>Hints and answer checking are available.</li></ul><Notice tone="warn">Using a hint or a check marks the attempt as <strong>assisted</strong> and excludes it from independent benchmarks. Seeing these tasks now also means a later attempt on this trial counts as a repeat.</Notice></div>}
      <p className="mt-4 flex gap-2 text-[13px] text-muted"><FlaskConical size={16} className="shrink-0" />Practical tasks run in the ZainSim training simulator, not on Cisco IOS.</p></Modal>
  </>
}
