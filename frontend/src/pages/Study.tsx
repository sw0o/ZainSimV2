import { useQuery } from '@tanstack/react-query'
import { CalendarCheck, Download, FileText, Flame, Repeat } from 'lucide-react'
import { useState } from 'react'
import { Link, useNavigate } from 'react-router'
import { Head } from '../components/Layout'
import { Badge, Bar, Button, Card, Empty, ErrorState, Loading, Stat, useToast } from '../components/ui'
import { api } from '../lib/api'
import { dur, pages, TYPE } from '../lib/format'
import { BOX_NAME, dueIn, level, useGoal, weeks } from '../lib/study'

const HEAT = ['var(--inset)', 'color-mix(in srgb, var(--s1) 28%, var(--inset))', 'color-mix(in srgb, var(--s1) 50%, var(--inset))', 'color-mix(in srgb, var(--s1) 75%, var(--inset))', 'var(--s1)']
const dayName = (iso: string) => new Date(iso + 'T12:00:00').toLocaleDateString(undefined, { weekday: 'short' })

export default function Study() {
  const nav = useNavigate(), toast = useToast(), [goal, setGoal] = useGoal(), [busy, setBusy] = useState(false), [size, setSize] = useState(20)
  const act = useQuery({ queryKey: ['study-activity', goal], queryFn: () => api(`/study/activity?goal=${goal}`) })
  const deck = useQuery({ queryKey: ['study-deck'], queryFn: () => api('/study/deck') })
  if (act.isPending || deck.isPending) return <Loading />
  if (act.isError || deck.isError) return <ErrorState error={act.error ?? deck.error} retry={() => { act.refetch(); deck.refetch() }} />
  const a = act.data, d = deck.data
  const review = async () => { setBusy(true); try { const r = await api('/study/review', { body: { size } }); nav(`/attempt/${r.id}`) } catch (e) { toast('err', (e as Error).message) } finally { setBusy(false) } }
  const maxF = Math.max(1, ...d.forecast.map((f: any) => f.n)), active = d.due.length + d.scheduled.length
  return <>
    <Head title="Study plan" sub="Missed questions come back on a spaced schedule until you answer them correctly several times in a row. Everything here is worked out from your attempt history.">
      <Link to="/report"><Button variant="outline"><FileText size={16} />Progress report</Button></Link></Head>
    <div className="grid grid-cols-2 gap-5 lg:grid-cols-4">
      <Card><Stat label="Current streak" value={<span className="inline-flex items-center gap-2"><Flame size={24} className={a.streak.current ? 'text-warn' : 'text-muted'} />{a.streak.current} day{a.streak.current === 1 ? '' : 's'}</span>} sub={a.streak.current && !a.streak.alive_today ? 'Answer a question today to keep it' : `Best ${a.streak.best} day${a.streak.best === 1 ? '' : 's'}`} /></Card>
      <Card><Stat label="Today" value={`${a.today.answered} / ${goal}`} sub={a.today.goal_met ? 'Daily goal met' : `${goal - a.today.answered} more to reach your goal`} tone={a.today.goal_met ? 'ok' : undefined} /><div className="mt-3"><Bar value={(100 * a.today.answered) / goal} tone={a.today.goal_met ? 'var(--ok)' : undefined} label="Progress toward today's goal" /></div></Card>
      <Card><Stat label="Last 7 days" value={`${a.week.answered}`} sub={`questions, ${dur(a.week.seconds)} active, goal met on ${a.week.goal_days} day${a.week.goal_days === 1 ? '' : 's'}`} /></Card>
      <Card><Stat label="Due for review" value={`${d.due.length}`} sub={active ? `${active} in the deck, ${d.retired} retired` : 'Missed questions appear here'} tone={d.due.length ? 'warn' : undefined} /></Card>
    </div>

    <div className="mt-5 grid grid-cols-1 gap-5 lg:grid-cols-[1.4fr_1fr] [&>*]:min-w-0">
      <Card title="Spaced review" action={active > 0 && <a href="/api/study/export/review.csv" className="inline-flex items-center gap-1 text-sm text-primary-ink hover:underline"><Download size={14} />CSV</a>}>
        {d.tracked ? <>
          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={review} loading={busy} disabled={!d.due.length}><Repeat size={16} />{d.due.length ? `Review ${Math.min(size, d.due.length)} due question${Math.min(size, d.due.length) === 1 ? '' : 's'}` : 'Nothing due now'}</Button>
            <label className="flex items-center gap-2 text-sm text-muted">Session size<select value={size} onChange={(e) => setSize(Number(e.target.value))} className="rounded-md border border-line bg-inset px-2 py-1 text-ink">{[10, 20, 30, 40].map((n) => <option key={n}>{n}</option>)}</select></label>
            {!d.due.length && d.next_due_at && <span className="text-sm text-muted">Next question is due {dueIn(d.next_due_at)}.</span>}
          </div>
          <p className="mt-3 text-xs text-muted">Review sessions run in Try Mode and are not independent evidence, so they never change your skill mastery or benchmarks. A correct, unassisted answer moves a question to the next box; a miss sends it back to the first.</p>
          <h3 className="mt-5 mb-2 text-sm font-medium">Boxes</h3>
          <ul className="space-y-2">{d.boxes.map((b: any) => <li key={b.box} className="grid grid-cols-[110px_1fr_40px] items-center gap-3 text-[13px]"><span className="text-ink2">{b.box === 0 ? 'Relearn' : `Box ${b.box}, ${BOX_NAME[b.box]}`}</span><Bar value={active ? (100 * b.n) / active : 0} label={`${b.n} questions`} /><span className="tnum text-right text-ink2">{b.n}</span></li>)}</ul>
          {d.due.length > 0 && <><h3 className="mt-5 mb-2 text-sm font-medium">Due now</h3><ul className="divide-y divide-line text-sm">{d.due.slice(0, 12).map((q: any) => <li key={q.qid} className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2"><span className="font-mono text-xs text-muted">{q.code}</span><span className="min-w-[9rem] flex-1 truncate">{q.skill_names.join(', ')}</span><Badge>{TYPE[q.type] ?? q.type}</Badge>{q.lapses > 0 && <Badge tone="err">missed {q.lapses + 1}×</Badge>}<span className="text-xs text-muted">p. {pages(q.pages)}</span></li>)}</ul>{d.due.length > 12 && <p className="mt-2 text-xs text-muted">and {d.due.length - 12} more</p>}</>}
        </> : <Empty icon={<Repeat size={28} />} title="No missed questions yet">Finish a trial or retest. Every question you miss is added here and scheduled for review.</Empty>}
      </Card>
      <div className="space-y-5">
        <Card title="Coming up">{active ? <div className="flex h-36 items-end gap-2" role="img" aria-label="Questions due over the next seven days">{d.forecast.map((f: any, i: number) => <div key={f.date} className="flex flex-1 flex-col items-center gap-1"><span className="tnum text-xs text-ink2">{f.n}</span><div className="w-full rounded-t-md" style={{ height: `${Math.max(3, (90 * f.n) / maxF)}px`, background: i === 0 ? 'var(--s2)' : 'var(--s1)' }} /><span className="text-xs text-muted">{i === 0 ? 'Today' : dayName(f.date)}</span></div>)}</div> : <p className="text-sm text-muted">The 7-day review forecast appears once questions are in the deck.</p>}</Card>
        <Card title="Daily goal"><label className="flex items-center gap-3 text-sm"><span className="text-ink2">Questions per day</span><input type="number" min={1} max={500} value={goal} onChange={(e) => setGoal(Number(e.target.value))} className="tnum w-20 rounded-md border border-line bg-inset px-2 py-1 text-ink" /></label><p className="mt-2 text-xs text-muted">Saved in this browser. A day counts toward the streak when at least one question is answered.</p></Card>
      </div>
    </div>

    <Card className="mt-5" title="Study activity" action={<span className="text-xs text-muted">{a.streak.study_days} study day{a.streak.study_days === 1 ? '' : 's'} in total</span>}>
      <div className="scroll overflow-x-auto"><div className="flex gap-[3px]" role="img" aria-label={`Questions answered per day over the last ${a.days.length} days`}>{weeks(a.days).map((w: any[]) => <div key={w[0].date} className="flex flex-col gap-[3px]">{w.map((x: any) => <div key={x.date} title={`${x.date}: ${x.answered} answered, ${dur(x.seconds)} active`} className="size-[13px] rounded-[3px]" style={{ background: HEAT[level(x.answered, goal)] }} />)}</div>)}</div></div>
      <div className="mt-3 flex items-center gap-1.5 text-xs text-muted"><CalendarCheck size={14} />Less{HEAT.map((c) => <span key={c} className="size-[11px] rounded-[3px]" style={{ background: c }} />)}More. Full colour means the daily goal was met.</div>
    </Card>
  </>
}
