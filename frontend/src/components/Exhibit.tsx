import { Maximize2, Minus, Plus } from 'lucide-react'
import { useState } from 'react'
import Topology from './Topology'
import { Button, Modal } from './ui'

export type Ex = { kind: 'cli' | 'topology'; title: string; text?: string; topo?: any }
function Cli({ text, size }: { text: string; size: number }) {
  return <pre className="scroll overflow-auto rounded-[10px] border border-line bg-inset p-3.5 font-mono leading-[1.5] text-ink2" style={{ fontSize: size }} tabIndex={0}>{text}</pre>
}
export default function Exhibits({ list }: { list: Ex[] }) {
  const [open, setOpen] = useState<number | null>(null)
  const [size, setSize] = useState(14)
  if (!list.length) return null
  return <div className="space-y-4">{list.map((e, i) => <figure key={i}><figcaption className="mb-1.5 flex items-center justify-between text-[13px] text-muted"><span className="font-medium text-ink2">{e.title}</span><button onClick={() => setOpen(i)} className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 hover:text-ink" aria-label={`Enlarge exhibit ${e.title}`}><Maximize2 size={13} />Enlarge</button></figcaption>
    {e.kind === 'cli' ? <Cli text={e.text!} size={12.5} /> : <Topology topo={e.topo} height={300} />}</figure>)}
    <Modal wide open={open != null} onClose={() => setOpen(null)} title={open != null ? list[open].title : ''}>
      {open != null && (list[open].kind === 'cli' ? <><div className="mb-3 flex gap-2"><Button size="sm" variant="subtle" aria-label="Smaller text" onClick={() => setSize((s) => Math.max(10, s - 2))}><Minus size={14} /></Button><Button size="sm" variant="subtle" aria-label="Larger text" onClick={() => setSize((s) => Math.min(26, s + 2))}><Plus size={14} /></Button></div><Cli text={list[open].text!} size={size} /></> : <Topology topo={list[open].topo} height="68vh" />)}
    </Modal></div>
}
