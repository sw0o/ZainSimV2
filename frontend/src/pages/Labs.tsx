import { useQuery } from '@tanstack/react-query'
import { CircleCheck, CircleSlash } from 'lucide-react'
import { useState } from 'react'
import LabConsole from '../components/LabConsole'
import { Head } from '../components/Layout'
import { Badge, Button, Card, ErrorState, Loading } from '../components/ui'
import { api } from '../lib/api'

export default function Labs() {
  const d = useQuery({ queryKey: ['caps'], queryFn: () => api('/labs/capabilities') })
  const s = useQuery({ queryKey: ['sandbox'], queryFn: () => api('/sandbox', { method: 'POST' }) })
  const [open, setOpen] = useState(false)
  if (d.isPending) return <Loading />
  if (d.isError) return <ErrorState error={d.error} retry={() => d.refetch()} />
  return <>
    <Head title="Lab engine" sub="What actually runs behind the device consoles on this Mac."><Button onClick={() => setOpen((o) => !o)} disabled={!s.data}>{open ? 'Close sandbox' : 'Open practice sandbox'}</Button></Head>
    {open && s.data && <div className="mb-6"><LabConsole base="/sandbox" topo={s.data.topology} resetLabel="Reset sandbox" height="h-[820px]" /><p className="mt-2 text-[13px] text-muted">Free practice. It is not graded and does not count as evidence. Hosts use <code className="code">ip 10.0.0.10 255.255.255.0 10.0.0.1</code>.</p></div>}
    <div className="cascade grid gap-5 lg:grid-cols-3">{d.data.map((p: any) => <Card key={p.provider} className={p.available ? 'lg:col-span-3' : 'lg:col-span-1'}><div className="flex flex-wrap items-center gap-2">{p.available ? <CircleCheck size={18} className="text-ok" /> : <CircleSlash size={18} className="text-muted" />}<h2 className="font-semibold">{p.title}</h2><Badge tone={p.available ? 'ok' : 'mute'}>{p.available ? 'In use' : 'Not available'}</Badge><Badge tone={p.authentic ? 'info' : 'warn'}>{p.authentic ? 'Authentic network OS' : 'Limited simulation'}</Badge></div><p className="mt-2 text-sm text-ink2">{p.detail}</p><div className="mt-4 grid gap-6 md:grid-cols-2">{p.features.length > 0 && <div><h3 className="mb-1.5 text-sm font-medium">Evaluated from network state</h3><ul className="list-disc space-y-1 pl-5 text-sm text-ink2 marker:text-muted">{p.features.map((x: string) => <li key={x}>{x}</li>)}</ul></div>}<div className={p.features.length ? '' : 'md:col-span-2'}><h3 className="mb-1.5 text-sm font-medium">{p.available ? 'Not simulated' : 'What it would need'}</h3><ul className="list-disc space-y-1 pl-5 text-sm text-ink2 marker:text-muted">{p.limitations.map((x: string) => <li key={x}>{x}</li>)}</ul></div></div></Card>)}</div>
  </>
}
