import { BarChart3, ClipboardList, FlaskConical, LayoutDashboard, LogOut, Moon, Settings, Sun, Target } from 'lucide-react'
import { Suspense } from 'react'
import { NavLink, Outlet } from 'react-router'
import { useLogout, useMe, useTheme } from '../lib/session'
import Tour from './tour/Tour'
import { cx, Loading } from './ui'

export function Logo({ size = 34 }: { size?: number }) {
  return <svg width={size} height={size} viewBox="0 0 32 32" aria-hidden><rect width="32" height="32" rx="8" fill="#2563EB" /><path d="M9 10h14L10 22h13" stroke="#fff" strokeWidth="2.6" fill="none" strokeLinecap="round" strokeLinejoin="round" /><circle cx="9" cy="10" r="2.4" fill="#fff" /><circle cx="23" cy="22" r="2.4" fill="#5EEAD4" /></svg>
}
const NAV = [['/', 'Dashboard', LayoutDashboard], ['/assessments', 'Assessments', ClipboardList], ['/skills', 'Skills', BarChart3], ['/benchmarks', 'Benchmarks', Target], ['/labs', 'Lab engine', FlaskConical], ['/settings', 'Settings', Settings]] as const

export default function Layout() {
  const me = useMe(), logout = useLogout(), { theme, toggle } = useTheme()
  return <div className="flex h-full flex-col lg:flex-row">
    <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-surface focus:p-3">Skip to content</a>
    <aside className="flex shrink-0 items-center gap-2 border-b border-line bg-surface px-3 py-2 lg:w-[230px] lg:flex-col lg:items-stretch lg:border-r lg:border-b-0 lg:px-3.5 lg:py-5">
      <div className="flex items-center gap-2.5 px-1.5 lg:mb-6"><Logo /><div className="hidden sm:block"><div className="text-[17px] leading-5 font-semibold tracking-tight">ZainSim</div><div className="text-xs text-muted">CCNA assessment</div></div></div>
      <nav aria-label="Main" className="scroll flex flex-1 gap-1 overflow-x-auto lg:flex-col">{NAV.map(([to, label, I]) => <NavLink key={to} to={to} end={to === '/'} data-tour={to} className={({ isActive }) => cx('flex items-center gap-3 rounded-[9px] px-3 py-2 text-sm font-medium whitespace-nowrap transition-colors', isActive ? 'bg-primary-soft text-ink' : 'text-muted hover:bg-raised hover:text-ink')}>{({ isActive }) => <><I size={18} className={isActive ? 'text-primary-ink' : ''} /><span className="hidden md:inline">{label}</span><span className="sr-only md:hidden">{label}</span></>}</NavLink>)}</nav>
      <div className="flex items-center gap-1 lg:mt-4 lg:border-t lg:border-line lg:pt-4"><div className="hidden min-w-0 flex-1 px-1.5 lg:block"><div className="truncate text-sm font-medium">{me.data?.display_name}</div><div className="truncate text-xs text-muted">@{me.data?.username}</div></div>
        <button onClick={toggle} aria-label={theme === 'dark' ? 'Use light theme' : 'Use dark theme'} className="rounded-lg p-2 text-muted hover:bg-raised hover:text-ink">{theme === 'dark' ? <Sun size={17} /> : <Moon size={17} />}</button><button onClick={logout} aria-label="Sign out" className="rounded-lg p-2 text-muted hover:bg-raised hover:text-ink"><LogOut size={17} /></button></div>
    </aside>
    <main id="main" className="scroll min-w-0 flex-1 overflow-auto"><div className="mx-auto max-w-[1240px] px-5 py-7 lg:px-9"><Suspense fallback={<Loading />}><Outlet /></Suspense></div></main>
    <Tour />
  </div>
}
export function Head({ title, sub, children }: { title: string; sub?: React.ReactNode; children?: React.ReactNode }) {
  return <header className="mb-6 flex flex-wrap items-end justify-between gap-4"><div><h1 className="text-[26px] leading-8 font-semibold tracking-tight">{title}</h1>{sub && <p className="mt-1 max-w-2xl text-sm text-muted">{sub}</p>}</div>{children}</header>
}
