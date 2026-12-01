import { AlertCircle, ChevronLeft, ChevronRight, CloudOff, Flag, LayoutGrid, HelpCircle, Lightbulb, ListChecks, Loader2, Pause, Play, Send, ShieldCheck, Timer, X } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router'
import Exhibits from '../components/Exhibit'
import LabConsole from '../components/LabConsole'
import { Logo } from '../components/Layout'
import Choice from '../components/questions/Choice'
import Dnd from '../components/questions/Dnd'
import Dropdown from '../components/questions/Dropdown'
import { Badge, Button, cx, ErrorState, Loading, Modal, Notice, Rich, useToast } from '../components/ui'
import { focusWhenFree, roving, useAnnounce, usePageTitle } from '../lib/a11y'
import { api, ApiError, uid } from '../lib/api'
import { incomplete, reviewSet } from '../lib/cert'
import { clock, MOD, pages, plural, PRACTICAL, TYPE } from '../lib/format'

type Save = 'saved' | 'saving' | 'offline'
type Job = { pos: number; value: any; id: string; text: boolean }
/** Serialised autosave. Every discrete answer change is sent in order, so the revision history is
 *  complete. Typing in text fields is debounced. Failures retry with the same id, which the server de-duplicates. */
function useAutosave(aid: string, onFatal: (e: ApiError) => void) {
  const [state, set] = useState<Save>('saved')
  const queue = useRef<Job[]>([])
  const run = useRef<Promise<void> | null>(null)
  const fatal = useRef(onFatal)
  fatal.current = onFatal
  const flush = useCallback((): Promise<void> => {
    if (run.current) return run.current
    run.current = (async () => {
      let wait = 600
      while (queue.current.length) {
        const job = queue.current[0]
        set('saving')
        try {
          await api(`/attempts/${aid}/q/${job.pos}/answer`, { method: 'PUT', body: { value: job.value, client_id: job.id } })
          queue.current.shift(); wait = 600
        } catch (e) {
          if (e instanceof ApiError && e.status < 500) { queue.current.shift(); fatal.current(e) } else { set('offline'); await new Promise((r) => setTimeout(r, wait)); wait = Math.min(wait * 2, 8000) }
        }
      }
      set('saved')
    })().finally(() => { run.current = null })
    return run.current
  }, [aid])
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined)
  const save = useCallback((pos: number, value: any, text: boolean) => {
    const last = queue.current.at(-1), inflight = run.current && queue.current.length === 1
    if (text && last?.text && last.pos === pos && !inflight) queue.current[queue.current.length - 1] = { pos, value, id: uid(), text }
    else queue.current.push({ pos, value, id: uid(), text })
    set('saving'); clearTimeout(timer.current); timer.current = setTimeout(() => void flush(), text ? 500 : 0)
  }, [flush])
  const settle = useCallback(async () => { clearTimeout(timer.current); if (queue.current.length || run.current) { await flush(); if (queue.current.length) await flush() } }, [flush])
  useEffect(() => { const h = (e: BeforeUnloadEvent) => { if (queue.current.length) e.preventDefault() }; addEventListener('beforeunload', h); return () => removeEventListener('beforeunload', h) }, [])
  return { state, save, settle }
}
/** Active time: counted only while the window is visible and there was input in the last 90 seconds. */
function useActivity(aid: string, pos: number | null) {
  const acc = useRef(0), last = useRef(performance.now()), input = useRef(performance.now()), n = useRef(0), queue = useRef<any[]>([])
  const tickNow = useCallback(() => { const t = performance.now(); if (document.visibilityState === 'visible' && t - input.current < 90000) acc.current += Math.min(t - last.current, 5000); last.current = t }, [])
  const send = useCallback(async (p: number | null, keepalive = false) => {
    tickNow()
    if (p && acc.current > 250) { queue.current.push({ id: uid(), type: 'heartbeat', pos: p, n: n.current++, active_ms: Math.round(acc.current) }); acc.current = 0 }
    if (!queue.current.length) return
    const batch = queue.current.splice(0, 80)
    try { await api(`/attempts/${aid}/events`, { body: { events: batch }, keepalive }) } catch (e) { if (!(e instanceof ApiError)) queue.current.unshift(...batch) }
  }, [aid, tickNow])
  useEffect(() => {
    if (!pos) return
    last.current = input.current = performance.now(); acc.current = 0
    const i1 = setInterval(tickNow, 1000), i2 = setInterval(() => void send(pos), 8000)
    const inp = () => { input.current = performance.now() }
    const vis = () => { queue.current.push({ id: uid(), type: document.visibilityState === 'visible' ? 'focus' : 'blur', pos, n: n.current++ }); void send(pos, true); last.current = performance.now() }
    for (const e of ['pointermove', 'keydown', 'pointerdown', 'wheel']) addEventListener(e, inp, { passive: true })
    document.addEventListener('visibilitychange', vis)
    return () => { clearInterval(i1); clearInterval(i2); for (const e of ['pointermove', 'keydown', 'pointerdown', 'wheel']) removeEventListener(e, inp); document.removeEventListener('visibilitychange', vis) }
  }, [pos, send, tickNow])
  return send
}

export default function Workspace() {
  const { id = '' } = useParams(), nav = useNavigate(), toast = useToast(), say = useAnnounce()
  const [att, setAtt] = useState<any>(null)
  const [q, setQ] = useState<any>(null)
  const [val, setVal] = useState<any>(null)
  const [err, setErr] = useState<unknown>(null)
  const [now, setNow] = useState(Date.now() / 1000)
  const [skew, setSkew] = useState(0)
  const [sess, setSess] = useState({ base: 0, at: 0 })
  const [modal, setModal] = useState<'submit' | 'nav' | null>(null)
  const [busy, setBusy] = useState(false)
  const [hint, setHint] = useState('')
  const [fb, setFb] = useState<any>(null)
  // Certification simulation: the end-of-exam review screen and the active review loop (positions to step through).
  const [screen, setScreen] = useState(false)
  const [loop, setLoop] = useState<number[] | null>(null)
  const pos = q?.pos ?? null
  const total = useRef(0)
  const closed = useCallback((e: unknown) => {
    if (e instanceof ApiError && e.status === 409 && /closed/.test(e.message) && !/Forward/.test(e.message)) { toast('info', 'This attempt has been closed.'); nav(`/results/${id}`, { replace: true }) } else toast('err', (e as Error).message)
  }, [id, nav, toast])
  const auto = useAutosave(id, closed)
  const send = useActivity(id, att?.status === 'active' ? pos : null)

  const load = useCallback(async () => {
    const a = await api(`/attempts/${id}`)
    if (!['active', 'paused'].includes(a.status)) { nav(`/results/${id}`, { replace: true }); return null }
    setAtt(a); total.current = a.n; setSkew(a.server_now - Date.now() / 1000); setSess({ base: a.session_seconds, at: Date.now() / 1000 })
    return a
  }, [id, nav])
  const openQ = useCallback(async (p: number) => {
    const r = await api(`/attempts/${id}/q/${p}/open`, { method: 'POST' })
    setQ(r); setVal(r.answer); setHint(r.hint ?? ''); setFb(r.feedback ?? null)
    setAtt((a: any) => a && { ...a, current_pos: p, items: a.items.map((i: any) => (i.pos === p ? { ...i, visited: true } : i)) })
    say(`Question ${p} of ${total.current}, ${TYPE[r.question.type] ?? r.question.type}${r.locked ? ', locked' : ''}${r.flagged ? ', flagged' : ''}.`)
    document.getElementById('qtop')?.scrollTo(0, 0)
    // Move focus to the new question so screen readers read it and Tab starts from the top.
    focusWhenFree('qstem')
  }, [id, say])
  const boot = useRef(false)
  useEffect(() => { if (boot.current) return; boot.current = true; load().then((a) => a && a.status === 'active' && openQ(a.current_pos)).catch(setErr) }, [load, openQ])
  useEffect(() => { const t = setInterval(() => setNow(Date.now() / 1000), 500); return () => clearInterval(t) }, [])
  const exam = att?.mode === 'exam'
  const left = att ? (exam ? att.deadline_at - (now + skew) : att.duration_s - sess.base - (att.status === 'active' ? now - sess.at : 0)) : 0
  const ended = useRef(false)
  useEffect(() => { if (att && exam && left <= 0 && !ended.current) { ended.current = true; auto.settle().finally(() => setTimeout(() => nav(`/results/${id}`, { replace: true }), 1200)) } }, [att, exam, left, auto, id, nav])
  useEffect(() => { if (!att) return; const t = setInterval(() => api(`/attempts/${id}/clock`).then((c) => { setSkew(c.server_now - Date.now() / 1000); if (!['active', 'paused'].includes(c.status)) nav(`/results/${id}`, { replace: true }) }).catch(() => {}), 30000); return () => clearInterval(t) }, [att, id, nav])

  const saveWas = useRef<Save>('saved')
  useEffect(() => { const s0 = saveWas.current; saveWas.current = auto.state; if (auto.state === 'offline' && s0 !== 'offline') say('Your answer is not saved yet. ZainSim keeps retrying.', 'assertive'); else if (auto.state === 'saved' && s0 === 'offline') say('Saved again. Nothing was lost.') }, [auto.state, say])
  const warned = useRef<Set<number>>(new Set())
  useEffect(() => {
    if (!att || att.status !== 'active') return
    for (const m of [30, 10, 5, 1]) if (left <= m * 60 && left > m * 60 - 30 && !warned.current.has(m)) { warned.current.add(m); say(`${m} minute${m > 1 ? 's' : ''} left.`, 'assertive') }
    if (exam && left <= 0 && !warned.current.has(0)) { warned.current.add(0); say('Time is up. Your answers are being submitted.', 'assertive') }
  }, [att, left, exam, say])
  usePageTitle(att ? (pos ? `Question ${pos} of ${att.n}, ${att.title}` : att.title) : undefined)
  const item = att?.items.find((i: any) => i.pos === pos)
  const patch = (p: any) => setAtt((a: any) => ({ ...a, items: a.items.map((i: any) => (i.pos === pos ? { ...i, ...p } : i)) }))
  const change = (v: any) => {
    setVal(v)
    const b = q.question.body
    const complete = b.options ? v.selected.length === b.select : b.mode === 'order' ? true : v.map ? Object.keys(v.map).length === b.items.length : v.blanks ? Object.keys(b.blanks).every((k) => v.blanks[k]) : true
    const empty = !Object.values(v).some((x: any) => (Array.isArray(x) ? x.length : x && typeof x === 'object' ? Object.values(x).some(Boolean) : x))
    patch({ answered: !empty || (PRACTICAL.includes(q.question.type) && item?.answered), complete })
    auto.save(pos, v, 'doc' in v || ('explanation' in v && v.cause === val?.cause))
  }
  const st = (p: any) => { setQ((x: any) => ({ ...x, ...p })); if ('flagged' in p) say(p.flagged ? 'Flagged.' : 'Flag removed.'); if ('not_sure' in p) say(p.not_sure ? 'Marked not sure.' : 'Not sure removed.'); if ('flagged' in p || 'not_sure' in p) patch(p); api(`/attempts/${id}/q/${pos}/state`, { body: p }).catch(closed) }
  const go = useCallback(async (p: number) => {
    if (busy || p < 1 || p > att.n) return
    setBusy(true)
    try { await auto.settle(); await send(pos); await openQ(p) } catch (e) { closed(e) } finally { setBusy(false) }
  }, [busy, att, auto, send, pos, openQ, closed])
  const pause = async () => { try { await auto.settle(); await send(pos); await api(`/attempts/${id}/pause`, { method: 'POST' }); await load(); say('Paused. The session clock is stopped.'); focusWhenFree('resume') } catch (e) { closed(e) } }
  const resume = async () => { try { await api(`/attempts/${id}/resume`, { method: 'POST' }); const a = await load(); if (a) await openQ(a.current_pos) } catch (e) { closed(e) } }
  const submit = async () => { setBusy(true); try { await auto.settle(); await send(pos); await api(`/attempts/${id}/submit`, { method: 'POST' }); nav(`/results/${id}`, { replace: true }) } catch (e) { closed(e) } finally { setBusy(false) } }
  const check = async () => { setBusy(true); try { await auto.settle(); const r = await api(`/attempts/${id}/q/${pos}/check`, { method: 'POST' }); setFb(r); say(r.evidence ? `Current score ${Math.round(r.score * 100)} percent. ${r.evidence.checks.filter((c: any) => c.passed).length} of ${r.evidence.checks.length} requirements pass.` : `${r.correct ? 'Correct.' : r.score > 0 ? `Partly correct, ${Math.round(r.score * 100)} percent.` : 'Not correct.'} ${(r.explanation ?? '').replace(/[`*]/g, '')}`); if (r.locked) { setQ((x: any) => ({ ...x, locked: true })); patch({ locked: true }) } setAtt((a: any) => ({ ...a, assisted: true })) } catch (e) { toast('err', (e as Error).message) } finally { setBusy(false) } }
  const getHint = async () => { try { const r = await api(`/attempts/${id}/q/${pos}/hint`, { method: 'POST' }); setHint(r.hint); say(`Hint. ${String(r.hint).replace(/[`*]/g, '')}`); setAtt((a: any) => ({ ...a, assisted: true })) } catch (e) { toast('err', (e as Error).message) } }
  const forward = att?.nav_policy === 'forward'
  const cert = att?.nav_policy === 'cert'
  useEffect(() => { if (!cert) return; const h = (e: BeforeUnloadEvent) => e.preventDefault(); addEventListener('beforeunload', h); return () => removeEventListener('beforeunload', h) }, [cert])
  const toScreen = async () => { try { await auto.settle(); await send(pos) } catch (e) { closed(e) } setLoop(null); setScreen(true) }
  const fromScreen = async (p: number, set: number[] | null) => { setLoop(set); setScreen(false); await go(p) }
  const nextInLoop = loop && pos ? loop.find((p) => p > pos) : undefined
  const reachedEnd = !!att?.items.at(-1)?.visited
  useEffect(() => {
    const h = (e: KeyboardEvent) => {
      if (!e.altKey || e.metaKey || e.ctrlKey || !q) return
      if (e.code === 'KeyN') { e.preventDefault(); void go(pos + 1) } else if (e.code === 'KeyP' && !forward) { e.preventDefault(); void go(pos - 1) } else if (e.code === 'KeyF') { e.preventDefault(); st({ flagged: !q.flagged }) } else if (e.code === 'KeyU' && !cert) { e.preventDefault(); st({ not_sure: !q.not_sure }) }
    }
    addEventListener('keydown', h); return () => removeEventListener('keydown', h)
  })
  const labActivity = useCallback(() => setAtt((a: any) => a && { ...a, items: a.items.map((i: any) => (i.pos === pos ? { ...i, answered: true } : i)) }), [pos])
  const counts = useMemo(() => ({ done: att?.items.filter((i: any) => i.answered).length ?? 0, flag: att?.items.filter((i: any) => i.flagged).length ?? 0, ns: att?.items.filter((i: any) => i.not_sure).length ?? 0 }), [att])
  if (err) return <div className="mx-auto mt-24 max-w-xl"><ErrorState error={err} retry={() => location.reload()} /></div>
  if (!att) return <div className="p-8"><Loading /></div>
  const x = q?.question, practical = x && PRACTICAL.includes(x.type)
  const key = fb?.locked ? fb.key : undefined
  const low = left < 600
  const conf = roving((q?.confidence ?? 0) - 1)
  const common = { q: x, value: val, onChange: change, locked: q?.locked || (exam && left <= 0) }

  return <div className="flex h-full flex-col">
    <header className="glass glass-line relative z-10 flex flex-wrap items-center gap-x-4 gap-y-2 border-b px-4 py-2">
      {cert ? <Logo size={30} /> : <button onClick={async () => { await auto.settle(); await send(pos); nav('/assessments') }} aria-label="Leave to assessments" className="rounded-lg"><Logo size={30} /></button>}
      <div className="min-w-0"><div className="text-sm leading-5 font-semibold">{att.title}</div><div className="flex items-center gap-1.5 text-xs text-muted">{cert ? 'Certification simulation, ZainSim practice' : exam ? 'Exam Mode' : 'Try Mode'}{forward && ', forward only'}{att.assisted && <Badge tone="warn">Assisted</Badge>}</div></div>
      <div className="hidden min-w-36 flex-1 items-center gap-3 md:flex"><div className="h-1.5 max-w-64 flex-1 rounded-full bg-inset" role="progressbar" aria-valuenow={counts.done} aria-valuemin={0} aria-valuemax={att.n} aria-valuetext={`${counts.done} of ${att.n} answered`} aria-label="Answered"><div className="fill h-1.5 rounded-full bg-primary" style={{ width: `${(100 * counts.done) / att.n}%` }} /></div><span className="tnum text-[13px] text-muted">{counts.done}/{att.n} answered</span></div>
      <span className="flex-1 md:hidden" />
      <span className="flex items-center gap-1.5 text-[13px] text-muted" data-testid="save-state">{auto.state === 'saving' ? <><Loader2 size={14} aria-hidden className="animate-spin" />Saving</> : auto.state === 'offline' ? <><CloudOff size={14} aria-hidden className="text-err" />Not saved, retrying</> : <><ShieldCheck size={14} aria-hidden className="text-ok" />Saved</>}</span>
      <div className={cx('tnum flex items-center gap-2 rounded-lg border px-3 py-1.5 font-mono text-[15px] font-semibold', low ? 'border-err/50 bg-err-soft text-err' : 'border-line bg-inset')} role="timer" aria-label="Time left"><Timer size={15} aria-hidden />{left < 0 && !exam ? '+' + clock(-left) : clock(left)}</div>
      {!exam && att.status === 'active' && <Button size="sm" variant="subtle" onClick={pause}><Pause size={14} />Pause</Button>}
      {cert ? !screen && reachedEnd && <Button size="sm" variant="subtle" onClick={toScreen}><LayoutGrid size={15} />Review screen</Button> : <>
        <Button size="sm" variant="subtle" onClick={() => setModal('nav')}><ListChecks size={15} />Questions</Button>
        <Button size="sm" onClick={() => setModal('submit')}><Send size={14} />Submit</Button></>}
    </header>
    {cert && screen ? <ReviewScreen items={att.items} n={att.n} open={(p, set) => void fromScreen(p, set)} end={() => setModal('submit')} />
      : att.status === 'paused' ? <div className="grid flex-1 place-items-center p-6"><div className="card rise max-w-md p-8 text-center"><Pause aria-hidden className="mx-auto mb-3 text-primary-ink" size={30} /><h1 className="text-xl font-semibold">Paused</h1><p className="mt-2 mb-5 text-sm text-muted">The session clock is stopped. Every answer and lab command is saved.</p><Button id="resume" size="lg" onClick={resume}><Play size={16} aria-hidden />Resume</Button></div></div>
      : !q ? <div className="p-8"><Loading /></div> : <>
        <main id="qtop" className="scroll min-h-0 flex-1 overflow-auto"><div className={cx('page mx-auto px-5 py-6', practical ? 'h-full max-w-[1680px]' : x.exhibits.length ? 'max-w-[1400px]' : 'max-w-[880px]')} key={x.code} data-code={x.code}>
          <div className={cx(practical ? 'grid h-full min-h-[520px] gap-5 xl:grid-cols-[minmax(340px,420px)_1fr]' : x.exhibits.length ? 'grid gap-7 xl:grid-cols-[1.1fr_1fr]' : '')}>
            <div className={cx('min-w-0', practical && 'scroll min-h-0 xl:-ml-1 xl:overflow-auto xl:pr-1 xl:pl-1')}>
              <div id="qmeta" className="mb-3 flex flex-wrap items-center gap-2"><span className="tnum text-sm font-semibold">Question {pos} <span className="font-normal text-muted">of {att.n}</span></span><Badge tone="info">{TYPE[x.type]}</Badge>{!x.official && <Badge>Supplemental</Badge>}{q.locked && <Badge tone="warn">Locked</Badge>}</div>
              <h1 id="qstem" tabIndex={-1} aria-describedby="qmeta" className="mb-5 text-[19px] leading-[1.55] font-medium tracking-[-0.006em] outline-none"><Rich text={x.stem} /></h1>
              {practical && <Practical x={x} val={val ?? {}} change={change} locked={common.locked} exam={exam} fb={fb} />}
              {!practical && x.exhibits.length > 0 && <Exhibits list={x.exhibits} />}
              {!practical && x.exhibits.length === 0 && <Body {...common} correct={key} />}
              {hint && <div className="mt-5"><Notice tone="info"><strong>Hint.</strong> {hint}</Notice></div>}
              {fb && !practical && x.exhibits.length === 0 && <Feedback fb={fb} />}
            </div>
            {!practical && x.exhibits.length > 0 && <div className="min-w-0"><Body {...common} correct={key} />{fb && <Feedback fb={fb} />}</div>}
            {practical && <LabConsole key={x.code} base={`/attempts/${id}/q/${pos}/lab`} topo={x.body.topology} disabled={common.locked} onActivity={labActivity} />}
          </div></div></main>
        <footer className="glass glass-line relative z-10 flex flex-wrap items-center gap-2 border-t px-4 py-2.5">
          {cert ? <label className="flex cursor-pointer items-center gap-2 rounded-md px-2 py-1 text-sm font-medium select-none hover:bg-raised" title={`${MOD}+F`} aria-keyshortcuts="Alt+F"><input type="checkbox" className="size-4 accent-[var(--warn)]" checked={!!q.flagged} onChange={() => st({ flagged: !q.flagged })} />Mark for review{q.flagged && <Flag size={14} aria-hidden className="fill-warn text-warn" />}</label> : <>
          <Button size="sm" variant={q.flagged ? 'outline' : 'ghost'} aria-pressed={q.flagged} onClick={() => st({ flagged: !q.flagged })} title={`${MOD}+F`} aria-keyshortcuts="Alt+F"><Flag size={15} aria-hidden className={q.flagged ? 'fill-warn text-warn' : ''} />{q.flagged ? 'Flagged' : 'Flag'}</Button>
          <Button size="sm" variant={q.not_sure ? 'outline' : 'ghost'} aria-pressed={q.not_sure} onClick={() => st({ not_sure: !q.not_sure })} title={`${MOD}+U`} aria-keyshortcuts="Alt+U"><HelpCircle size={15} aria-hidden className={q.not_sure ? 'text-warn' : ''} />Not sure</Button>
          <div className="ml-2 flex items-center gap-1" role="radiogroup" aria-label="Confidence from 1 (guess) to 5 (certain)" onKeyDown={conf.onKeyDown}><span className="mr-1 hidden text-[13px] text-muted sm:inline">Confidence</span>{[1, 2, 3, 4, 5].map((c) => <button type="button" key={c} role="radio" {...conf.tab(c - 1)} aria-checked={q.confidence === c} aria-label={`Confidence ${c} of 5`} onClick={() => st({ confidence: c })} className={cx('press tnum size-8 rounded-md border text-[13px] font-semibold', q.confidence === c ? 'border-primary bg-primary text-white' : 'border-line text-muted hover:border-line2 hover:text-ink')}>{c}</button>)}</div></>}
          <span className="flex-1" />
          {!exam && <><Button size="sm" variant="ghost" onClick={getHint} disabled={!!hint}><Lightbulb size={15} />Hint</Button><Button size="sm" variant="ghost" onClick={check} loading={busy} disabled={q.locked}><AlertCircle size={15} />Check</Button></>}
          {!forward && <Button variant="subtle" onClick={() => go(pos - 1)} disabled={pos === 1 || busy} title={`${MOD}+P`} aria-keyshortcuts="Alt+P"><ChevronLeft size={16} aria-hidden />Previous</Button>}
          {cert && loop && <span className="tnum text-[13px] text-muted">Reviewing {loop.indexOf(pos) + 1} of {loop.length}</span>}
          {cert && (loop || pos === att.n) ? nextInLoop ? <Button onClick={() => go(nextInLoop)} disabled={busy}>Next<ChevronRight size={16} /></Button> : <Button onClick={toScreen} disabled={busy}><LayoutGrid size={15} />Review screen</Button>
            : pos < att.n ? <Button onClick={() => go(pos + 1)} disabled={busy} title={`${MOD}+N`} aria-keyshortcuts="Alt+N">{forward ? 'Submit and continue' : 'Next'}<ChevronRight size={16} /></Button> : <Button onClick={() => setModal('submit')}>Finish<Send size={15} /></Button>}
        </footer></>}
    <Modal wide open={modal === 'nav'} onClose={() => setModal(null)} title="Questions">
      <div className="mb-4 flex flex-wrap gap-4 text-[13px] text-muted"><span>{counts.done} answered</span><span>{att.n - counts.done} unanswered</span><span>{counts.flag} flagged</span><span>{counts.ns} not sure</span>{forward && <span className="text-warn">Forward-only: earlier questions are closed.</span>}<span className="w-full">Shortcuts: {MOD}+N next, {MOD}+P previous, {MOD}+F flag, {MOD}+U not sure.</span></div>
      <div className="grid grid-cols-[repeat(auto-fill,minmax(52px,1fr))] gap-2">{att.items.map((i: any) => <button type="button" key={i.pos} aria-current={i.pos === pos ? 'step' : undefined} disabled={forward && i.pos !== pos && i.pos !== pos + 1} onClick={() => { setModal(null); void go(i.pos) }} title={TYPE[i.type]} aria-label={`Question ${i.pos}, ${TYPE[i.type]}, ${i.answered ? (i.complete ? 'answered' : 'partly answered') : 'unanswered'}${i.flagged ? ', flagged' : ''}${i.not_sure ? ', not sure' : ''}${PRACTICAL.includes(i.type) ? ', practical' : ''}${i.pos === pos ? ', current' : ''}`} className={cx('tnum relative h-11 rounded-lg border text-sm font-medium disabled:opacity-40', i.pos === pos ? 'border-primary-ink ring-2 ring-primary-ink' : 'border-line', i.answered ? (i.complete ? 'bg-primary text-white' : 'bg-primary-soft text-ink') : 'bg-raised text-ink2')}>{i.pos}{i.flagged && <Flag size={11} aria-hidden className="absolute top-1 right-1 fill-warn text-warn" />}{i.not_sure && <HelpCircle size={11} aria-hidden className="absolute right-1 bottom-1 text-warn" />}{PRACTICAL.includes(i.type) && <span className="absolute bottom-1 left-1.5 size-1.5 rounded-full bg-teal" />}</button>)}</div>
      <div className="mt-4 flex flex-wrap gap-4 text-xs text-muted" aria-hidden><span className="flex items-center gap-1.5"><i className="size-3 rounded bg-primary" />Answered</span><span className="flex items-center gap-1.5"><i className="size-3 rounded border border-line bg-primary-soft" />Partly answered</span><span className="flex items-center gap-1.5"><i className="size-2 rounded-full bg-teal" />Practical task</span></div>
    </Modal>
    <Modal open={modal === 'submit'} onClose={() => setModal(null)} title={cert ? 'End the exam?' : 'Submit this attempt?'} footer={<><Button variant="ghost" onClick={() => setModal(null)}><X size={15} />{cert ? 'Back to review' : 'Keep working'}</Button><Button onClick={submit} loading={busy}>{cert ? 'End exam' : 'Submit attempt'}</Button></>}>
      <p className="text-ink2">You answered {counts.done} of {att.n}. {att.n - counts.done > 0 && <strong className="text-warn">{att.n - counts.done} unanswered {plural(att.n - counts.done, 'question scores', 'questions score')} zero.</strong>} {counts.flag > 0 && `${counts.flag} ${plural(counts.flag, 'is', 'are')} flagged.`}</p><p className="mt-3 text-sm text-muted">After submission the attempt is graded and can no longer be changed.</p></Modal>
  </div>
}
function Body(p: any) { return p.q.type === 'dnd' ? <Dnd {...p} /> : p.q.type === 'dropdown' ? <Dropdown {...p} correct={p.correct?.blanks} /> : <Choice {...p} correct={p.correct?.correct} /> }
function Feedback({ fb }: { fb: any }) {
  return <div className="rise mt-5"><Notice tone={fb.correct ? 'ok' : fb.score > 0 ? 'warn' : 'err'}><strong>{fb.correct ? 'Correct.' : fb.score > 0 ? `Partly correct (${Math.round(fb.score * 100)}%).` : 'Not correct.'}</strong> <Rich text={fb.explanation ?? ''} />{fb.pages && <span className="mt-1 block text-muted">Jeremy pages {pages(fb.pages)}</span>}</Notice></div>
}
const ta = 'mt-1.5 w-full rounded-[9px] border border-line2 bg-inset px-3 py-2 text-sm text-ink placeholder:text-muted'
function Practical({ x, val, change, locked, exam, fb }: any) {
  const b = x.body
  return <div className="space-y-5">
    <section className="card p-4"><h2 className="mb-2 text-sm font-semibold">Requirements</h2><ol className="list-decimal space-y-1.5 pl-5 text-sm text-ink2 marker:text-muted">{b.objectives.map((o: string, i: number) => <li key={i}><Rich text={o} /></li>)}</ol></section>
    {x.type === 'troubleshoot' && <section className="card p-4"><h2 id="cause-h" className="mb-1 text-sm font-semibold">Root cause</h2><p className="mb-3 text-[13px] text-muted">Counts 35%. Repair counts 45% and verification after your last change 20%.</p><div className="space-y-2" role="radiogroup" aria-labelledby="cause-h">{b.causes.map((c: any) => <label key={c.id} className={cx('flex cursor-pointer gap-2.5 rounded-lg border px-3 py-2 text-sm focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-primary-ink', val.cause === c.id ? 'border-primary bg-primary-soft' : 'border-line')}><input type="radio" name="cause" className="mt-1 accent-[var(--primary)]" checked={val.cause === c.id} disabled={locked} onChange={() => change({ ...val, cause: c.id })} /><Rich text={c.text} /></label>)}</div><label className="mt-3 block text-sm font-medium">Explain the fault<textarea className={ta} rows={3} disabled={locked} value={val.explanation ?? ''} onChange={(e) => change({ ...val, explanation: e.target.value })} placeholder="Saved for your review. It is not graded." /></label></section>}
    {x.type === 'lab' && <section className="card p-4"><h2 className="mb-1 text-sm font-semibold">Documentation</h2><p className="mb-3 text-[13px] text-muted">Read these facts from your finished network. They count 10%, and verification commands after your last change another 10%.</p><div className="space-y-3">{b.doc_fields.map((f: any) => <label key={f.id} className="block text-sm">{f.label}<input className={ta} disabled={locked} value={val.doc?.[f.id] ?? ''} onChange={(e) => change({ doc: { ...(val.doc ?? {}), [f.id]: e.target.value } })} /></label>)}</div></section>}
    {x.type === 'config' && <p className="text-[13px] text-muted">Work directly in the device consoles. The grader reads the resulting network state, so any valid configuration is accepted.</p>}
    <section className="card p-4"><h2 className="mb-1 text-sm font-semibold">Validation status</h2>{exam ? <p className="text-[13px] text-muted">Hidden in Exam Mode. Every requirement is validated when you submit.</p> : fb?.evidence ? <><p className="mb-2 text-sm">Current score {Math.round(fb.score * 100)}%</p><ul className="space-y-1.5 text-[13px]">{fb.evidence.checks.map((c: any) => <li key={c.id} className="flex gap-2"><span className={cx('font-medium', c.passed ? 'text-ok' : 'text-err')}>{c.passed ? 'Pass' : 'Fail'}</span><span className="text-ink2">{c.desc}</span></li>)}{fb.evidence.verify?.map((c: any, i: number) => <li key={'v' + i} className="flex gap-2"><span className={c.passed ? 'text-ok' : 'text-err'}>{c.passed ? 'Pass' : 'Fail'}</span><span className="text-ink2">Verification: {c.desc}</span></li>)}</ul></> : <p className="text-[13px] text-muted">Select Check to validate the current network state. This marks the attempt as assisted.</p>}</section>
  </div>
}
/** Certification simulation review screen: every item with its status, and loops through all, incomplete or marked items. */
function ReviewScreen({ items, n, open, end }: { items: any[]; n: number; open: (p: number, set: number[] | null) => void; end: () => void }) {
  const inc = reviewSet(items, 'incomplete'), fl = reviewSet(items, 'flagged')
  return <main className="scroll min-h-0 flex-1 overflow-auto" data-testid="review-screen"><div className="mx-auto max-w-[1100px] px-6 py-6">
    <h1 className="text-xl font-semibold">Review screen</h1>
    <p className="mt-1.5 max-w-3xl text-sm text-ink2">The exam clock is still running. Select an item to return to it, or review a group of items in order. When you end the review, the exam ends and cannot be reopened.</p>
    <div className="mt-4 flex flex-wrap gap-4 text-[13px] text-muted"><span className="tnum">{n - inc.length} complete</span><span className={cx('tnum', inc.length > 0 && 'font-medium text-warn')}>{inc.length} incomplete</span><span className="tnum">{fl.length} marked for review</span></div>
    <div className="card mt-4 overflow-hidden"><table className="w-full text-sm"><thead className="bg-inset"><tr className="text-left text-muted"><th className="px-4 py-2 font-medium">Item</th><th className="px-4 py-2 font-medium">Status</th><th className="px-4 py-2 font-medium">Marked</th><th className="px-4 py-2 font-medium">Item</th><th className="px-4 py-2 font-medium">Status</th><th className="px-4 py-2 font-medium">Marked</th></tr></thead>
      <tbody>{Array.from({ length: Math.ceil(items.length / 2) }, (_, r) => <tr key={r} className="border-t border-line">{[items[r], items[r + Math.ceil(items.length / 2)]].map((i, k) => i ? <Cells key={k} i={i} open={() => open(i.pos, null)} /> : <td key={k} colSpan={3} />)}</tr>)}</tbody></table></div>
    <div className="sticky bottom-0 mt-5 flex flex-wrap items-center gap-2 border-t border-line bg-bg/95 py-3 backdrop-blur">
      <Button variant="subtle" onClick={() => open(1, reviewSet(items, 'all'))}>Review all</Button>
      <Button variant="subtle" onClick={() => open(inc[0], inc)} disabled={!inc.length}>Review incomplete ({inc.length})</Button>
      <Button variant="subtle" onClick={() => open(fl[0], fl)} disabled={!fl.length}>Review marked ({fl.length})</Button>
      <span className="flex-1" />
      <Button onClick={end}><Send size={15} />End review</Button>
    </div>
  </div></main>
}
function Cells({ i, open }: { i: any; open: () => void }) {
  return <><td className="px-4 py-1.5"><button onClick={open} className="tnum font-medium text-primary-ink hover:underline" aria-label={`Go to item ${i.pos}`}>Item {i.pos}</button> <span className="text-xs text-muted">{TYPE[i.type]}</span></td>
    <td className="px-4 py-1.5">{incomplete(i) ? <span className="font-medium text-warn">{i.visited ? 'Incomplete' : 'Unseen'}</span> : <span className="text-ink2">Complete</span>}</td>
    <td className="px-4 py-1.5">{i.flagged ? <Flag size={14} className="fill-warn text-warn" aria-label="Marked for review" /> : null}</td></>
}
