import { Background, BaseEdge, Controls, EdgeLabelRenderer, Handle, Position, ReactFlow, type ReactFlowInstance, type EdgeProps, type NodeProps } from '@xyflow/react'
import '@xyflow/react/dist/style.css'
import { Laptop, Layers, Router, Server, Network as SwitchIcon } from 'lucide-react'
import { memo, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { cx } from './ui'

export type Topo = { devices: Record<string, { kind: string; x: number; y: number; ip?: string; gw?: string }>; links: string[][] }
export type LinkState = { a: string; ai: string; b: string; bi: string; up: boolean }
const ICON: Record<string, any> = { router: Router, switch: SwitchIcon, l3switch: Layers, pc: Laptop }
const KIND: Record<string, string> = { router: 'Router', switch: 'Switch', l3switch: 'Layer 3 switch', pc: 'Host' }

const hidden = { opacity: 0, left: 46, top: 27, transform: 'translate(-50%,-50%)', width: 1, height: 1, minWidth: 0, minHeight: 0, border: 0 } as const
const Dev = memo(({ data }: NodeProps) => {
  const d = data as any
  const I = d.name.startsWith('SRV') ? Server : ICON[d.kind]
  return <div className={cx('flex flex-col items-center', d.onPick && 'cursor-pointer')} style={{ width: 92 }}>
    <Handle type="target" position={Position.Top} style={hidden} /><Handle type="source" position={Position.Top} style={hidden} />
    <div className={cx('grid size-[54px] place-items-center rounded-xl border-2 bg-surface transition-colors', d.active ? 'border-primary-ink text-primary-ink' : 'border-line2 text-ink2', d.kind === 'pc' && 'rounded-full')}><I size={25} strokeWidth={1.7} /></div>
    <div className="mt-1 rounded bg-surface/90 px-1.5 text-[13px] font-semibold">{d.name}</div>
    {d.ip && <div className="tnum rounded bg-surface/90 px-1 font-mono text-[11.5px] text-muted">{d.ip}</div>}
  </div>
})
const Spot = memo(({ data }: NodeProps) => <div style={{ width: 76, height: 36 }} className="nodrag nopan grid place-items-center">{(data as any).content as ReactNode}</div>)

function Wire({ id, sourceX: sx, sourceY: sy, targetX: tx, targetY: ty, data }: EdgeProps) {
  const d = data as any
  const len = Math.hypot(tx - sx, ty - sy) || 1
  const nx = -(ty - sy) / len, ny = (tx - sx) / len, o = d.offset
  const ax = sx + nx * o, ay = sy + ny * o, bx = tx + nx * o, by = ty + ny * o
  const at = (t: number) => ({ x: ax + (bx - ax) * t, y: ay + (by - ay) * t })
  const k = Math.min(0.4, 58 / len)
  const steep = Math.abs(bx - ax) < Math.abs(by - ay) * 0.2 ? 34 : Math.abs(bx - ax) < Math.abs(by - ay) ? Math.sign((bx - ax) * (by - ay)) * 22 : 0
  const color = d.up === false ? 'var(--err)' : d.up === true ? 'var(--ok)' : 'var(--line2)'
  const lab = (p: { x: number; y: number }, t: string) => <div style={{ position: 'absolute', transform: `translate(-50%,-50%) translate(${p.x + steep}px,${p.y}px)` }} className="rounded bg-bg px-1 font-mono text-[11.5px] text-ink2">{t}</div>
  return <><BaseEdge id={id} path={`M ${ax} ${ay} L ${bx} ${by}`} style={{ stroke: color, strokeWidth: 2, strokeDasharray: d.up === false ? '5 4' : undefined }} />
    {!d.hide && <EdgeLabelRenderer>{lab(at(k), d.ai)}{lab(at(1 - k), d.bi)}</EdgeLabelRenderer>}</>
}
const FIT = { padding: 0.12, maxZoom: 1.5 }
const nodeTypes = { dev: Dev, spot: Spot }
const edgeTypes = { wire: Wire }
const nice = (s: string) => s.replace(/^([gfes])(\d)/i, (_, a, n) => a.toUpperCase() + n)
const key = (s: string) => s.toLowerCase().replace(/gigabitethernet/, 'g').replace(/fastethernet/, 'f').replace(/ethernet/, 'e').replace(/serial/, 's')

export default function Topology({ topo, height = 320, active, onPick, links, spots, label = 'Network topology' }: { topo: Topo; height?: number | string; active?: string; onPick?: (d: string) => void; links?: LinkState[]; spots?: { id: string; x: number; y: number; content: ReactNode }[]; label?: string }) {
  const devices = useMemo(() => {
    if (spots) return topo.devices
    // Wide, short panels: close up the rows so labels stay readable.
    const ys = [...new Set(Object.values(topo.devices).map((d) => d.y))].sort((a, b) => a - b)
    const at: Record<number, number> = {}
    ys.forEach((y, i) => { at[y] = i === 0 ? 0 : at[ys[i - 1]] + Math.min(y - ys[i - 1], 116) })
    return Object.fromEntries(Object.entries(topo.devices).map(([n, d]) => [n, { ...d, y: at[d.y] }]))
  }, [topo, spots])
  const nodes = useMemo(() => [
    ...Object.entries(devices).map(([n, d]) => ({ id: n, type: 'dev', position: { x: d.x - 46, y: d.y - 27 }, data: { name: n, kind: d.kind, ip: d.ip, active: n === active, onPick: !!onPick }, ariaLabel: `${KIND[d.kind]} ${n}${d.ip ? ', ' + d.ip : ''}${onPick ? (n === active ? ', console open' : ', press Enter to open its console') : ''}`, ariaRole: onPick ? 'button' as const : 'img' as const, focusable: !!onPick, draggable: false, selectable: !!onPick, zIndex: 2 })),
    ...(spots ?? []).map((s) => ({ id: 'spot-' + s.id, type: 'spot', position: { x: s.x - 38, y: s.y - 18 }, data: { content: s.content }, draggable: false, selectable: false, focusable: false, zIndex: 5 })),
  ], [devices, active, onPick, spots])
  const edges = useMemo(() => {
    const groups: Record<string, number[]> = {}
    topo.links.forEach((l, i) => { (groups[[l[0], l[2]].sort().join('|')] ??= []).push(i) })
    return topo.links.map(([a, ai, b, bi], i) => {
      const g = groups[[a, b].sort().join('|')], k = g.indexOf(i)
      const up = links?.find((l) => l.a === a && l.b === b && key(l.ai) === key(ai))?.up
      return { id: 'e' + i, source: a, target: b, type: 'wire', focusable: false, data: { ai: nice(ai), bi: nice(bi), up, hide: !!spots, offset: (k - (g.length - 1) / 2) * 26 * (a < b ? 1 : -1) } }
    })
  }, [topo, links, spots])
  const box = useRef<HTMLDivElement>(null)
  const [rf, setRf] = useState<ReactFlowInstance<any, any> | null>(null)
  // Fit only once the panel has a real size, and again whenever that size changes (dialogs, resizing).
  useEffect(() => {
    if (!rf || !box.current) return
    let frame = 0
    const all = Object.values(devices), PAD = 22
    const x0 = Math.min(...all.map((d) => d.x)) - 50, x1 = Math.max(...all.map((d) => d.x)) + 50, y0 = Math.min(...all.map((d) => d.y)) - 27, y1 = Math.max(...all.map((d) => d.y)) + (all.some((d) => d.ip) ? 66 : 50)
    const view = (w: number, h: number) => { const zoom = Math.max(0.3, Math.min(1.5, (w - 2 * PAD) / (x1 - x0), (h - 2 * PAD) / (y1 - y0))); return { zoom, x: w / 2 - (zoom * (x0 + x1)) / 2, y: h / 2 - (zoom * (y0 + y1)) / 2 } }
    const fit = () => { cancelAnimationFrame(frame); frame = requestAnimationFrame(() => requestAnimationFrame(() => { if (box.current && box.current.clientHeight > 40) void rf.setViewport(view(box.current.clientWidth, box.current.clientHeight)) })) }
    const ro = new ResizeObserver(fit)
    ro.observe(box.current)
    const late = setTimeout(fit, 250)
    return () => { ro.disconnect(); cancelAnimationFrame(frame); clearTimeout(late) }
  }, [rf, devices])
  // Keyboard: Enter or Space on a focused device opens it, like a click.
  const keys = (e: React.KeyboardEvent) => {
    if (!onPick || (e.key !== 'Enter' && e.key !== ' ')) return
    const id = (e.target as HTMLElement).closest<HTMLElement>('.react-flow__node-dev')?.dataset.id
    if (id) { e.preventDefault(); onPick(id) }
  }
  // The drawing is not readable by screen readers, so the same facts are given as a list.
  const linkText = (l: string[]) => {
    const up = links?.find((x) => x.a === l[0] && x.b === l[2] && key(x.ai) === key(l[1]))?.up
    return `${l[0]} ${nice(l[1])} to ${l[2]} ${nice(l[3])}${up === true ? ', up' : up === false ? ', down' : ''}`
  }
  return <div ref={box} style={{ height }} className="relative w-full rounded-[10px] border border-line bg-inset" role="group" aria-label={label} onKeyDown={keys}>
    <div className="sr-only"><p>{Object.keys(topo.devices).length} devices:</p><ul>{Object.entries(topo.devices).map(([n, d]) => <li key={n}>{KIND[d.kind]} {n}{d.ip ? `, address ${d.ip}` : ''}</li>)}</ul><p>{topo.links.length} links:</p><ul>{topo.links.map((l, i) => <li key={i}>{linkText(l)}</li>)}</ul></div>
    <ReactFlow nodes={nodes} edges={edges} nodeTypes={nodeTypes} edgeTypes={edgeTypes} onInit={setRf} fitView fitViewOptions={FIT} minZoom={0.3} maxZoom={2.5} nodesConnectable={false} elementsSelectable={!!onPick} preventScrolling={false} zoomOnScroll={false}
      onNodeClick={(_, n) => n.type === 'dev' && onPick?.(n.id)} panOnDrag={!spots}><Background color="var(--line)" gap={22} size={1} />{!spots && <Controls showInteractive={false} />}</ReactFlow>
  </div>
}
