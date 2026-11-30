import { FlaskConical, RotateCcw } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { api } from '../lib/api'
import Terminal, { type Io } from './Terminal'
import Topology, { type LinkState, type Topo } from './Topology'
import { Badge, Button, cx, ErrorState, Modal, Skeleton } from './ui'

/** Topology plus device consoles. `base` is the lab API prefix. */
export default function LabConsole({ base, topo, disabled, onActivity, resetLabel = 'Reset lab', height = 'h-full' }: { base: string; topo: Topo; disabled?: boolean; onActivity?: () => void; resetLabel?: string; height?: string }) {
  const [lab, setLab] = useState<any>(null)
  const [err, setErr] = useState<unknown>(null)
  const [dev, setDev] = useState(Object.keys(topo.devices).find((d) => topo.devices[d].kind !== 'pc') ?? Object.keys(topo.devices)[0])
  const [links, setLinks] = useState<LinkState[]>([])
  const [ask, setAsk] = useState(false)
  const buf = useRef<Record<string, string>>({})
  const prompts = useRef<Record<string, string>>({})
  const [epoch, setEpoch] = useState(0)
  const [focus, setFocus] = useState(0)
  const load = useCallback((d: any) => {
    buf.current = {}; prompts.current = {}
    for (const x of d.devices) prompts.current[x.name] = x.prompt
    for (const h of d.history) buf.current[h.device] = (buf.current[h.device] ?? '') + `# ${h.line}\r\n` + (h.output ? h.output.replace(/\n/g, '\r\n') + '\r\n' : '')
    setLinks(d.links); setLab(d); setEpoch((e) => e + 1)
  }, [])
  const open = useCallback(() => { setErr(null); api(base, { method: 'POST' }).then(load).catch(setErr) }, [base, load])
  useEffect(open, [open])
  const pickDev = useCallback((d: string) => { setDev(d); setFocus((f) => f + 1) }, [])
  const io = useMemo<Io>(() => ({
    exec: async (line) => { const r = await api(base + '/exec', { body: { device: dev, line } }); prompts.current[dev] = r.prompt; setLinks(r.links); onActivity?.(); return r },
    assist: (line) => api(base + '/assist', { body: { device: dev, line } }),
  }), [base, dev, onActivity])
  const onText = useCallback((t: string) => { buf.current[dev] = ((buf.current[dev] ?? '') + t).slice(-60000) }, [dev])
  if (err) return <ErrorState error={err} retry={open} />
  if (!lab) return <Skeleton className="h-96" />
  return <div className={cx('flex min-h-0 min-w-0 flex-col gap-3', height)}>
    <div className="flex flex-wrap items-center gap-2"><Badge tone="warn" icon={<FlaskConical size={12} />}>{lab.authentic ? 'Authentic network OS' : 'Training simulation, not Cisco IOS'}</Badge><span className="text-[13px] text-muted">{links.filter((l) => l.up).length} of {links.length} links up</span><span className="flex-1" />{!disabled && <Button size="sm" variant="ghost" onClick={() => setAsk(true)}><RotateCcw size={14} />{resetLabel}</Button>}</div>
    <div className="h-[350px] shrink-0"><Topology topo={topo} height="100%" active={dev} onPick={pickDev} links={links} /></div>
    <div className="flex min-h-[330px] flex-1 flex-col rounded-[10px] border border-line">
      <div role="tablist" aria-label="Device consoles" className="scroll flex overflow-x-auto rounded-t-[10px] border-b border-line bg-raised">{Object.keys(topo.devices).map((d) => <button key={d} role="tab" aria-selected={dev === d} onClick={() => { setDev(d); setFocus((f) => f + 1) }} className={cx('border-b-2 px-4 py-2 text-[13px] font-medium whitespace-nowrap', dev === d ? 'border-primary-ink text-ink' : 'border-transparent text-muted hover:text-ink')}>{d}</button>)}</div>
      <div className="min-h-0 flex-1"><Terminal key={dev + epoch} device={dev} prompt={prompts.current[dev]} buffer={buf.current[dev] ?? ''} io={io} onText={onText} disabled={disabled} focusKey={focus} /></div>
    </div>
    <Modal open={ask} onClose={() => setAsk(false)} title="Reset this lab?" footer={<><Button variant="ghost" onClick={() => setAsk(false)}>Keep working</Button><Button variant="danger" onClick={() => { setAsk(false); api(base + '/reset', { method: 'POST' }).then(load).catch(setErr) }}>Reset</Button></>}>All devices return to the starting configuration. Your earlier commands stay in the event history but no longer count.</Modal>
  </div>
}
