import { AlertTriangle, CheckCircle2, Info, Loader2, X, XCircle } from 'lucide-react'
import { createContext, type ReactNode, useCallback, useContext, useEffect, useId, useRef, useState } from 'react'
import { roving } from '../lib/a11y'
import { useIndicator } from '../lib/motion'

const cx = (...a: (string | false | undefined | null)[]) => a.filter(Boolean).join(' ')
export { cx }

export function Button({ variant = 'primary', size = 'md', loading, className, children, ...p }: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'ghost' | 'outline' | 'danger' | 'subtle'; size?: 'sm' | 'md' | 'lg'; loading?: boolean }) {
  const v = { primary: 'bg-primary text-white hover:brightness-110', ghost: 'text-ink2 hover:bg-raised hover:text-ink', outline: 'border border-line2 text-ink hover:bg-raised', danger: 'bg-[#DC2626] text-white hover:brightness-110', subtle: 'bg-raised text-ink hover:bg-line border border-line' }[variant]
  const s = { sm: 'h-8 px-3 text-[13px] gap-1.5', md: 'h-10 px-4 text-sm gap-2', lg: 'h-12 px-6 text-[15px] gap-2' }[size]
  return <button type="button" {...p} disabled={p.disabled || loading} aria-busy={loading || undefined} className={cx('press inline-flex items-center justify-center rounded-[9px] font-medium disabled:opacity-45 whitespace-nowrap', v, s, className)}>{loading && <Loader2 size={16} aria-hidden className="animate-spin" />}{children}</button>
}
export function Card({ className, children, title, action, pad = true }: { className?: string; children: ReactNode; title?: ReactNode; action?: ReactNode; pad?: boolean }) {
  return <section className={cx('card', className)}>{title && <header className="flex items-center justify-between gap-4 px-5 pt-4 pb-1"><h2 className="text-[15px] font-semibold tracking-tight">{title}</h2>{action}</header>}<div className={pad ? 'p-5' : ''}>{children}</div></section>
}
const TONE: Record<string, string> = { ok: 'bg-ok-soft text-ok border-ok/30', warn: 'bg-warn-soft text-warn border-warn/30', err: 'bg-err-soft text-err border-err/30', info: 'bg-primary-soft text-primary-ink border-primary/40', mute: 'bg-raised text-muted border-line' }
export function Badge({ tone = 'mute', children, icon }: { tone?: string; children: ReactNode; icon?: ReactNode }) {
  return <span className={cx('inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap', TONE[tone] ?? TONE.mute)}>{icon}{children}</span>
}
export function Bar({ value, target, tone, label }: { value: number | null; target?: number; tone?: string; label?: string }) {
  const c = tone ?? (value == null ? 'var(--line2)' : 'var(--s1)')
  return <div className="relative h-2 w-full rounded-full bg-inset" role="img" aria-label={label ?? (value == null ? 'No data' : `${Math.round(value)} percent`)}><div className="fill h-2 rounded-full" style={{ width: `${Math.max(0, Math.min(100, value ?? 0))}%`, background: c }} />{target != null && <div className="absolute -top-1 h-4 w-0.5 bg-ink2" style={{ left: `${target}%` }} title={`Target ${target}%`} />}</div>
}
export function Stat({ label, value, sub, tone }: { label: string; value: ReactNode; sub?: ReactNode; tone?: string }) {
  return <div className="min-w-0"><div className="text-[13px] text-muted">{label}</div><div className="tnum mt-1 text-[28px] leading-none font-semibold tracking-tight" style={tone ? { color: `var(--${tone})` } : undefined}>{value}</div>{sub && <div className="mt-1.5 text-[13px] text-ink2">{sub}</div>}</div>
}
export function Empty({ icon, title, children }: { icon?: ReactNode; title: string; children?: ReactNode }) {
  return <div className="flex flex-col items-center px-6 py-10 text-center"><div className="mb-3 text-muted">{icon}</div><p className="font-medium">{title}</p><div className="mt-1 max-w-md text-sm text-muted">{children}</div></div>
}
export function Notice({ tone = 'info', children }: { tone?: 'info' | 'warn' | 'err' | 'ok'; children: ReactNode }) {
  const I = { info: Info, warn: AlertTriangle, err: XCircle, ok: CheckCircle2 }[tone]
  return <div className={cx('flex gap-3 rounded-[10px] border px-4 py-3 text-sm', TONE[tone])} role={tone === 'err' ? 'alert' : 'note'}><I size={18} aria-hidden className="mt-px shrink-0" /><div className="text-ink2 [&_strong]:text-ink">{children}</div></div>
}
export function Skeleton({ className }: { className?: string }) { return <div className={cx('skeleton', className)} aria-hidden /> }
export function Loading() { return <div className="space-y-4 p-1" role="status" aria-label="Loading"><Skeleton className="h-8 w-56" /><Skeleton className="h-36" /><Skeleton className="h-64" /></div> }
export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  return <Notice tone="err"><strong>This could not be loaded.</strong> {(error as Error)?.message}{retry && <Button size="sm" variant="outline" className="ml-3" onClick={retry}>Try again</Button>}</Notice>
}
export function Modal({ open, onClose, title, children, footer, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; footer?: ReactNode; wide?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null), titleId = useId()
  // Keep the last open content on screen while the sheet animates out, so it does not go blank mid-exit.
  const snap = useRef({ title, children, footer })
  if (open) snap.current = { title, children, footer }
  const [mounted, setMounted] = useState(open)
  useEffect(() => {
    const d = ref.current; if (!d) return
    if (open) { setMounted(true); d.removeAttribute('data-closing'); if (!d.open) d.showModal(); return }
    if (!d.open) return
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) { d.close(); setMounted(false); return }
    d.setAttribute('data-closing', '')
    const t = setTimeout(() => { d.close(); d.removeAttribute('data-closing'); setMounted(false) }, 190)
    return () => clearTimeout(t)
  }, [open])
  const c = snap.current
  return <dialog ref={ref} onCancel={(e) => { e.preventDefault(); onClose() }} onClick={(e) => { if (e.target === ref.current) onClose() }} aria-labelledby={open || mounted ? titleId : undefined} aria-label={open || mounted ? undefined : c.title} className={cx('sheet glass-strong glass-line m-auto rounded-[22px] border text-ink p-0', wide ? 'w-[min(1200px,94vw)]' : 'w-[min(520px,92vw)]')}>
    {open || mounted ? <div><header className="flex items-center justify-between border-b border-line/70 px-5 py-3.5"><h2 id={titleId} className="font-semibold">{c.title}</h2><button type="button" onClick={onClose} aria-label="Close" title="Close (Esc)" className="press rounded-full p-1.5 text-muted hover:bg-raised hover:text-ink"><X size={18} aria-hidden /></button></header><div className="scroll max-h-[76vh] overflow-auto p-5">{c.children}</div>{c.footer && <footer className="flex justify-end gap-2 border-t border-line/70 px-5 py-3.5">{c.footer}</footer>}</div> : null}
  </dialog>
}
export function Seg<T extends string>({ value, onChange, options, label }: { value: T; onChange: (v: T) => void; options: { value: T; label: string }[]; label: string }) {
  const box = useRef<HTMLDivElement>(null), thumb = useRef<HTMLSpanElement>(null)
  useIndicator(box, thumb, '[aria-checked="true"]', [value, options.length])
  const r = roving(options.findIndex((o) => o.value === value))
  return <div ref={box} role="radiogroup" aria-label={label} onKeyDown={r.onKeyDown} className="relative inline-flex rounded-[10px] border border-line bg-inset p-0.5"><span ref={thumb} aria-hidden className="indicator rounded-[8px] border border-line/60 bg-surface shadow-sm" />{options.map((o, i) => <button type="button" key={o.value} role="radio" {...r.tab(i)} aria-checked={value === o.value} onClick={() => onChange(o.value)} className={cx('press relative z-[1] rounded-[8px] px-3 py-1.5 text-[13px] font-medium', value === o.value ? 'text-ink' : 'text-muted hover:text-ink')}>{o.label}</button>)}</div>
}
/** Inline markup: `code` and **bold**. Content is plain text, never HTML. */
export function Rich({ text }: { text: string }) {
  return <>{text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g).map((p, i) => p.startsWith('`') ? <code key={i} className="code">{p.slice(1, -1)}</code> : p.startsWith('**') ? <strong key={i}>{p.slice(2, -2)}</strong> : p)}</>
}

type Toast = { id: number; tone: 'ok' | 'err' | 'info'; text: string; out?: boolean }
const Ctx = createContext<(tone: Toast['tone'], text: string) => void>(() => {})
export const useToast = () => useContext(Ctx)
export function ToastHost({ children }: { children: ReactNode }) {
  const [list, set] = useState<Toast[]>([])
  const push = useCallback((tone: Toast['tone'], text: string) => {
    const id = Date.now() + Math.random(); set((l) => [...l.slice(-2), { id, tone, text }])
    setTimeout(() => set((l) => l.map((t) => (t.id === id ? { ...t, out: true } : t))), 4780)
    setTimeout(() => set((l) => l.filter((t) => t.id !== id)), 5000)
  }, [])
  return <Ctx.Provider value={push}>{children}<div className="fixed right-5 bottom-5 z-50 space-y-2" role="status" aria-live="polite">{list.map((t) => <div key={t.id} className={cx(t.out ? 'toast-out' : 'toast-in', 'glass-strong w-80 rounded-[12px]')}><Notice tone={t.tone}>{t.text}</Notice></div>)}</div></Ctx.Provider>
}
