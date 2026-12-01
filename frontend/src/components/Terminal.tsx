import { FitAddon } from '@xterm/addon-fit'
import { Terminal as XT } from '@xterm/xterm'
import '@xterm/xterm/css/xterm.css'
import { useEffect, useRef } from 'react'

export type Io = { exec: (line: string) => Promise<{ output: string; prompt: string }>; assist: (line: string) => Promise<{ help?: string; line?: string }> }
/** Line-oriented terminal. `buffer` is the scrollback shown when the device is opened. */
export default function Terminal({ device, prompt, buffer, io, onText, disabled, focusKey, onLeave, describedBy, autoFocus }: { autoFocus?: boolean; focusKey?: number; device: string; prompt: string; buffer: string; io: Io; onText: (t: string) => void; disabled?: boolean; onLeave?: () => void; describedBy?: string }) {
  const el = useRef<HTMLDivElement>(null)
  const ref = useRef({ io, onText, prompt, onLeave })
  ref.current.io = io
  ref.current.onText = onText
  ref.current.onLeave = onLeave
  const term = useRef<XT | null>(null)
  useEffect(() => { term.current?.focus() }, [focusKey])
  useEffect(() => {
    const css = getComputedStyle(document.documentElement)
    const v = (n: string) => css.getPropertyValue(n).trim()
    const t = new XT({ fontFamily: '"JetBrains Mono Variable", Menlo, monospace', fontSize: 13, lineHeight: 1.3, cursorBlink: true, scrollback: 4000, screenReaderMode: true, disableStdin: disabled, theme: { background: v('--inset'), foreground: v('--ink2'), cursor: v('--primary-ink'), selectionBackground: v('--line2') } })
    term.current = t
    const fit = new FitAddon()
    t.loadAddon(fit)
    t.open(el.current!)
    // Tab is command completion here, so it cannot move focus. Escape leaves the console instead,
    // which keeps keyboard users from being trapped (WCAG 2.1.2).
    t.attachCustomKeyEventHandler((e) => { if (e.key === 'Escape' && !e.ctrlKey && !e.altKey && !e.metaKey) { if (e.type === 'keydown') { e.preventDefault(); ref.current.onLeave ? ref.current.onLeave() : t.blur() } return false } return true })
    const input = el.current!.querySelector('textarea')
    if (input) { input.setAttribute('aria-label', `Console of ${device}. Type commands and press Enter.`); if (describedBy) input.setAttribute('aria-describedby', describedBy) }
    const doFit = () => { try { fit.fit() } catch { /* hidden */ } }
    doFit()
    const ro = new ResizeObserver(doFit)
    ro.observe(el.current!)
    let line = '', pos = 0, busy = false, alive = true
    const hist: string[] = []
    let hi = 0
    const queue: string[] = []
    const out = (s: string) => { const x = s.replace(/\r?\n/g, '\r\n'); t.write(x); ref.current.onText(x) }
    let pr = ref.current.prompt
    t.write(buffer + pr)
    const redraw = () => { t.write('\r\x1b[K' + pr + line); const back = line.length - pos; if (back) t.write(`\x1b[${back}D`) }
    const run = async (l: string) => {
      busy = true
      ref.current.onText(pr + l + '\r\n')
      t.write('\r\n')
      try { const r = await ref.current.io.exec(l); if (!alive) return; if (r.output) out(r.output + '\n'); pr = r.prompt } catch (e) { if (alive) out(`[ZainSim] ${(e as Error).message}\n`) }
      if (!alive) return
      line = ''; pos = 0; busy = false
      t.write(pr)
      const nx = queue.shift()
      if (nx !== undefined) feed(nx)
    }
    const submit = () => { const l = line; if (l.trim()) { hist.push(l); hi = hist.length } void run(l) }
    const feed = (data: string) => {
      if (busy) { queue.push(data); return }
      if (data.length > 1 && !data.startsWith('\x1b')) { // paste
        const parts = data.replace(/\r\n?/g, '\n').split('\n')
        line = line.slice(0, pos) + parts[0] + line.slice(pos); pos += parts[0].length; redraw()
        if (parts.length > 1) { const rest = parts.slice(1).join('\n'); if (rest) queue.push(rest); submit() }
        return
      }
      switch (data) {
        case '\r': case '\n': return submit()
        case '\x7f': if (pos) { line = line.slice(0, pos - 1) + line.slice(pos); pos--; redraw() } return
        case '\x1b[D': if (pos) { pos--; t.write(data) } return
        case '\x1b[C': if (pos < line.length) { pos++; t.write(data) } return
        case '\x1b[A': if (hi > 0) { line = hist[--hi]; pos = line.length; redraw() } return
        case '\x1b[B': if (hi < hist.length) { hi++; line = hist[hi] ?? ''; pos = line.length; redraw() } return
        case '\x01': pos = 0; return redraw()
        case '\x05': pos = line.length; return redraw()
        case '\x15': line = ''; pos = 0; return redraw()
        case '\x03': out('^C\n'); line = ''; pos = 0; t.write(pr); return
        case '\x1a': t.write('^Z'); line = 'end'; return submit()
        case '\t': busy = true; void ref.current.io.assist(line).then((r) => { if (r.line) { line = r.line; pos = line.length } }).catch(() => {}).finally(() => { busy = false; if (alive) redraw() }); return
        case '?': busy = true; t.write('?\r\n'); void ref.current.io.assist(line + '?').then((r) => alive && out((r.help ?? '') + '\n')).catch(() => {}).finally(() => { busy = false; if (alive) redraw() }); return
      }
      if (data >= ' ' && !data.startsWith('\x1b')) { line = line.slice(0, pos) + data + line.slice(pos); pos++; if (pos === line.length) t.write(data); else redraw() }
    }
    const sub = t.onData(feed)
    if (autoFocus) t.focus()
    return () => { alive = false; sub.dispose(); ro.disconnect(); t.dispose() }
    // eslint-disable-next-line
  }, [device, disabled])
  return <div ref={el} className="h-full w-full overflow-hidden rounded-b-[10px] bg-inset" data-testid="terminal" />
}
