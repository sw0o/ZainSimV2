import { FlaskConical, RotateCcw } from 'lucide-react'
import { useCallback, useEffect, useId, useMemo, useRef, useState } from 'react'
import { roving, useAnnounce } from '../lib/a11y'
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
  const tabs = useRef<HTMLDivElement>(null), say = useAnnounce(), uid = useId()
  const up = links.filter((l) => l.up).length, prevUp = useRef<number | null>(null)
  // Tell screen-reader users when a command brings a link up or takes one down.
  useEffect(() => { if (!lab) return; if (prevUp.current != null && prevUp.current !== up) say(`${up} of ${links.length} links up.`); prevUp.current = up }, [up, links.length, lab, say])
  const load = useCallback((d: any) => {
    buf.current = {}; prompts.current = {}
    for (const x of d.devices) prompts.current[x.name] = x.prompt
    for (const h of d.history) buf.current[h.device] = (buf.current[h.device] ?? '') + `${h.prompt ?? '#'}${h.prompt ? '' : ' '}${h.line}\r\n` + (h.output ? h.output.replace(/\n/g, '\r\n') + '\r\n' : '')
    setLinks(d.links); setLab(d); setEpoch((e) => e + 1)
  }, [])
  const open = useCallback(() => { setErr(null); api(base, { method: 'POST' }).then(load).catch(setErr) }, [base, load])
  useEffect(open, [open])
  const typeHere = useRef(false)
  const pickDev = useCallback((d: string) => { typeHere.current = true; setDev(d); setFocus((f) => f + 1) }, [])
  const io = useMemo<Io>(() => ({
    exec: async (line) => { const r = await api(base + '/exec', { body: { device: dev, line } }); prompts.current[dev] = r.prompt; setLinks(r.links); if (r.changed) onActivity?.(); return r },
    assist: (line) => api(base + '/assist', { body: { device: dev, line } }),
  }), [base, dev, onActivity])
  const onText = useCallback((t: string) => { buf.current[dev] = ((buf.current[dev] ?? '') + t).slice(-60000) }, [dev])
  const names = Object.keys(topo.devices)
  const r = roving(names.indexOf(dev), (i) => { typeHere.current = false; setDev(names[i]) }, 'horizontal')
  const leave = () => tabs.current?.querySelector<HTMLElement>('[aria-selected="true"]')?.focus()
  if (err) return <ErrorState error={err} retry={open} />
  if (!lab) return <Skeleton className="h-96" />
  return <div className={cx('flex min-h-0 min-w-0 flex-col gap-3', height)}>
    <div className="flex flex-wrap items-center gap-2"><Badge tone="warn" icon={<FlaskConical size={12} />}>{lab.authentic ? 'Authentic network OS' : 'Training simulation, not Cisco IOS'}</Badge><span className="text-[13px] text-muted">{up} of {links.length} links up</span><span className="flex-1" />{!disabled && <Button size="sm" variant="ghost" onClick={() => setAsk(true)}><RotateCcw size={14} aria-hidden />{resetLabel}</Button>}</div>
    <div className="h-[clamp(200px,36vh,350px)] shrink-0"><Topology topo={topo} height="100%" active={dev} onPick={pickDev} links={links} /></div>
    <div className="flex min-h-[230px] flex-1 flex-col rounded-[10px] border border-line focus-within:border-primary-ink">
      <div ref={tabs} role="tablist" aria-label="Device consoles" onKeyDown={r.onKeyDown} className="scroll flex overflow-x-auto rounded-t-[10px] border-b border-line bg-raised">{names.map((d, i) => <button type="button" key={d} id={`${uid}-tab-${i}`} role="tab" {...r.tab(i)} aria-selected={dev === d} aria-controls={`${uid}-panel`} onClick={() => pickDev(d)} className={cx('border-b-2 px-4 py-2 text-[13px] font-medium whitespace-nowrap', dev === d ? 'border-primary-ink text-ink' : 'border-transparent text-muted hover:text-ink')}>{d}</button>)}
        <span className="flex-1" /><span id={`${uid}-keys`} className="hidden items-center px-3 text-xs whitespace-nowrap text-muted sm:flex">Tab completes, ? lists commands, Esc leaves the console</span></div>
      <div className="min-h-0 flex-1" role="tabpanel" id={`${uid}-panel`} aria-labelledby={`${uid}-tab-${names.indexOf(dev)}`}><Terminal key={dev + epoch} device={dev} prompt={prompts.current[dev]} buffer={buf.current[dev] ?? ''} io={io} onText={onText} disabled={disabled} focusKey={focus} autoFocus={typeHere.current} onLeave={leave} describedBy={`${uid}-keys`} /></div>
    </div>
    <Modal open={ask} onClose={() => setAsk(false)} title="Reset this lab?" footer={<><Button variant="ghost" onClick={() => setAsk(false)}>Keep working</Button><Button variant="danger" onClick={() => { setAsk(false); api(base + '/reset', { method: 'POST' }).then(load).catch(setErr) }}>Reset</Button></>}>All devices return to the starting configuration. Your earlier commands stay in the event history but no longer count.</Modal>
  </div>
}
