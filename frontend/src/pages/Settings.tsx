import { useQuery } from '@tanstack/react-query'
import { Compass, Download } from 'lucide-react'
import { Head } from '../components/Layout'
import { openTour } from '../components/tour/Tour'
import { Badge, Button, Card, ErrorState, Loading, Seg, Stat } from '../components/ui'
import { api } from '../lib/api'
import { useMe, useTheme } from '../lib/session'

export default function Settings() {
  const me = useMe(), { theme, toggle } = useTheme()
  const d = useQuery({ queryKey: ['status'], queryFn: () => api('/system/status') })
  if (d.isPending) return <Loading />
  if (d.isError) return <ErrorState error={d.error} retry={() => d.refetch()} />
  const v = d.data.validation
  return <>
    <Head title="Settings" />
    <div className="grid gap-5 lg:grid-cols-2">
      <Card title="Appearance"><Seg label="Theme" value={theme} onChange={(t) => t !== theme && toggle()} options={[{ value: 'dark', label: 'Dark' }, { value: 'light', label: 'Light' }]} /></Card>
      <Card title="Account"><p className="text-sm">{me.data?.display_name} <span className="text-muted">@{me.data?.username}</span></p><p className="mt-1 text-[13px] text-muted">Stored only on this Mac. Passwords are hashed with Argon2.</p></Card>
      <Card title="Backup"><p className="mb-4 text-sm text-ink2">Download a consistent copy of the database with every account, attempt and result. Sign-in sessions are left out.</p><a href="/api/system/backup" download className="inline-flex h-10 items-center gap-2 rounded-[9px] border border-line2 px-4 text-sm font-medium hover:bg-raised"><Download size={15} />Download backup</a></Card>
      <Card title="Keyboard shortcuts"><dl className="grid grid-cols-[auto_1fr] gap-x-5 gap-y-1.5 text-sm">{[['Option N', 'Next question'], ['Option P', 'Previous question'], ['Option F', 'Flag'], ['Option U', 'Not sure'], ['Tab, ?, ↑', 'Complete, help and history in consoles']].map(([k, t]) => <div key={k} className="contents"><dt><kbd className="code">{k}</kbd></dt><dd className="text-ink2">{t}</dd></div>)}</dl></Card>
      <Card className="lg:col-span-2"><div className="flex flex-wrap items-center gap-4"><div className="grid size-10 place-items-center rounded-xl bg-primary-soft text-primary-ink"><Compass size={19} /></div><div className="min-w-0 flex-1"><h2 className="text-[15px] font-semibold tracking-tight">Guided tour</h2><p className="text-sm text-ink2">A one-minute walk through exams, labs, skills and results. It opens once for every new account.</p></div><Button variant="outline" onClick={openTour}>Replay the tour</Button></div></Card>
      <Card className="lg:col-span-2" title="Question bank status" action={v && (v.errors.length ? <Badge tone="err">{v.errors.length} errors</Badge> : <Badge tone="ok">Validation passed</Badge>)}>{v ? <><div className="grid grid-cols-2 gap-5 sm:grid-cols-4"><Stat label="Trial tasks" value={v.trial_tasks} sub="Target 360" /><Stat label="Retest items" value={v.retest_items} />{Object.entries(v.by_method).map(([k, n]) => <Stat key={k} label={k} value={n as number} />)}</div><ul className="mt-5 space-y-1 text-[13px] text-muted">{Object.entries(v.method_notes).map(([k, t]) => <li key={k}><strong className="font-medium text-ink2">{k}</strong>: {t as string}.</li>)}</ul></> : <p className="text-sm text-muted">No validation report was found.</p>}<p className="mt-4 text-xs text-muted">ZainSim {d.data.version}, scoring version {d.data.scoring_version}</p></Card></div>
  </>
}
