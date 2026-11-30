import { useQuery } from '@tanstack/react-query'
import { BarChart3 } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router'
import { Head } from '../components/Layout'
import { SkillCard } from '../components/SkillCard'
import { Button, Card, Empty, ErrorState, Loading, Seg, useToast } from '../components/ui'
import { api } from '../lib/api'

export default function Skills() {
  const nav = useNavigate(), toast = useToast(), [sp] = useSearchParams(), only = sp.get('skill')
  const d = useQuery({ queryKey: ['skills'], queryFn: () => api('/analytics/skills') })
  const [f, setF] = useState<'all' | 'gaps' | 'mastered' | 'evidence'>('all')
  const [sel, setSel] = useState<string[]>(only ? [only] : [])
  const [busy, setBusy] = useState(false)
  if (d.isPending) return <Loading />
  if (d.isError) return <ErrorState error={d.error} retry={() => d.refetch()} />
  const start = async () => { setBusy(true); try { const r = await api('/retests', { body: { skills: sel.slice(0, 20), size: Math.min(40, Math.max(6, sel.length * 3)) } }); nav(`/attempt/${r.id}`) } catch (e) { toast('err', (e as Error).message) } finally { setBusy(false) } }
  const match = (s: any) => f === 'all' || (f === 'gaps' && s.labels.some((l: string) => /Gap|Error|Retest|Speed/.test(l))) || (f === 'mastered' && s.labels.includes('Mastered')) || (f === 'evidence' && s.labels.includes('Insufficient Evidence'))
  const any = d.data.skills.some((s: any) => s.observations)
  return <>
    <Head title="Skills" sub="Evidence from first exposures answered without hints or checking. Each label shows the rule that assigned it."><div className="flex flex-wrap items-center gap-3"><Seg label="Filter skills" value={f} onChange={setF} options={[{ value: 'all', label: 'All' }, { value: 'gaps', label: 'Gaps' }, { value: 'mastered', label: 'Mastered' }, { value: 'evidence', label: 'Needs evidence' }]} /><Button onClick={start} disabled={!sel.length} loading={busy}>Retest {sel.length || ''} selected</Button></div></Head>
    {!any && <Card className="mb-5"><Empty icon={<BarChart3 size={28} />} title="No evidence yet">Complete a trial to measure these skills. You can also select skills and start a retest session now.</Empty></Card>}
    {Object.entries(d.data.domains).map(([code, name]) => { const list = d.data.skills.filter((s: any) => s.domain === code && match(s)); return list.length ? <section key={code} className="mb-7"><h2 className="mb-3 text-lg font-semibold tracking-tight">{name as string}</h2><div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">{list.map((s: any) => <SkillCard key={s.code} s={s} compact={!s.observations} selected={sel.includes(s.code)} onSelect={() => setSel((x) => (x.includes(s.code) ? x.filter((c) => c !== s.code) : [...x, s.code]))} />)}</div></section> : null })}
  </>
}
