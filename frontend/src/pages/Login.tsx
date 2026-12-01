import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Logo } from '../components/Layout'
import { Button, Notice, Seg } from '../components/ui'
import { usePageTitle } from '../lib/a11y'
import { api } from '../lib/api'

const field = 'mt-1.5 h-11 w-full rounded-[9px] border border-line2 bg-inset px-3.5 text-[15px] text-ink placeholder:text-muted'
/** Signature graphic: a converged spanning tree, the kind of structure the exam asks about. */
// SMIL animation ignores the CSS reduced-motion rule, so it is left out explicitly.
const still = typeof matchMedia === 'function' && matchMedia('(prefers-reduced-motion: reduce)').matches
function Art() {
  const n: [number, number, string][] = [[260, 90, 'Root'], [110, 230, 'SW2'], [410, 230, 'SW3'], [60, 380, 'SW4'], [260, 380, 'SW5'], [460, 380, 'SW6']]
  const e: [number, number, boolean][] = [[0, 1, true], [0, 2, true], [1, 3, true], [1, 4, true], [2, 5, true], [2, 4, false], [1, 2, false], [4, 5, false]]
  return <svg viewBox="0 0 520 470" className="w-full max-w-[460px]" aria-hidden>{e.map(([a, b, on], i) => <line key={i} x1={n[a][0]} y1={n[a][1]} x2={n[b][0]} y2={n[b][1]} stroke={on ? '#3B82F6' : '#475B80'} strokeWidth={on ? 2.5 : 1.5} strokeDasharray={on ? undefined : '3 7'} />)}
    {!still && e.filter((x) => x[2]).map(([a, b], i) => <circle key={i} r="4" fill="#5EEAD4"><animateMotion dur={`${2.6 + i * 0.35}s`} repeatCount="indefinite" path={`M${n[a][0]} ${n[a][1]} L${n[b][0]} ${n[b][1]}`} /></circle>)}
    {n.map(([x, y, t], i) => <g key={i}><rect x={x - 34} y={y - 22} width="68" height="44" rx="11" fill={i ? '#111C30' : '#2563EB'} stroke={i ? '#31456B' : '#7CB0FF'} strokeWidth="1.5" /><text x={x} y={y + 5} textAnchor="middle" fontSize="14" fontWeight="600" fill="#F8FAFC">{t}</text></g>)}</svg>
}
export default function Login() {
  const qc = useQueryClient()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [f, set] = useState({ username: '', display_name: '', password: '' })
  const [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(''); setBusy(true)
    try { qc.setQueryData(['me'], await api(mode === 'login' ? '/auth/login' : '/auth/register', { body: f })) } catch (x) { setErr((x as Error).message) } finally { setBusy(false) }
  }
  usePageTitle(mode === 'login' ? 'Sign in' : 'Create an account')
  return <div className="grid min-h-full lg:grid-cols-[1.15fr_1fr]">
    <section aria-label="About ZainSim" className="relative hidden flex-col justify-between bg-[#0B1120] p-12 text-[#F8FAFC] lg:flex"><div className="flex items-center gap-3"><Logo size={40} /><span className="text-xl font-semibold tracking-tight">ZainSim</span></div><div className="grid place-items-center" aria-hidden><Art /></div><div className="max-w-lg"><p className="text-[30px] leading-9 font-semibold tracking-tight">Find out what you can build, not only what you can recall.</p><p className="mt-3 text-[#94A3B8]">Three 240-minute trials with live device consoles, graded on network state.</p></div></section>
    <main className="flex items-center justify-center p-6"><form onSubmit={submit} aria-labelledby="auth-title" className="rise w-full max-w-[380px]">
      <div className="mb-6 flex items-center gap-3 lg:hidden"><Logo /><span className="text-lg font-semibold">ZainSim</span></div>
      <h1 id="auth-title" className="text-2xl font-semibold tracking-tight">{mode === 'login' ? 'Sign in' : 'Create an account'}</h1><p className="mt-1 mb-5 text-sm text-muted">Accounts and results are stored only on this Mac.</p>
      <Seg label="Account" value={mode} onChange={(m) => { setMode(m); setErr('') }} options={[{ value: 'login', label: 'Sign in' }, { value: 'register', label: 'Create account' }]} />
      <div className="mt-5 space-y-4"><label className="block text-sm font-medium">Username<input className={field} autoComplete="username" required minLength={3} value={f.username} onChange={(e) => set({ ...f, username: e.target.value })} /></label>
        {mode === 'register' && <label className="block text-sm font-medium">Display name<input className={field} autoComplete="name" required value={f.display_name} onChange={(e) => set({ ...f, display_name: e.target.value })} /></label>}
        <label className="block text-sm font-medium">Password<input className={field} type="password" aria-describedby={mode === 'register' ? 'pw-rule' : undefined} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} required minLength={mode === 'register' ? 10 : 1} value={f.password} onChange={(e) => set({ ...f, password: e.target.value })} />{mode === 'register' && <span id="pw-rule" className="mt-1 block text-[13px] font-normal text-muted">At least 10 characters. It cannot be recovered if you forget it.</span>}</label></div>
      {err && <div className="mt-4"><Notice tone="err">{err}</Notice></div>}
      <Button type="submit" size="lg" className="mt-6 w-full" loading={busy}>{mode === 'login' ? 'Sign in' : 'Create account'}</Button></form></main></div>
}
