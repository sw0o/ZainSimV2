import '@fontsource-variable/inter'
import '@fontsource-variable/jetbrains-mono'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { lazy, StrictMode, Suspense } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import Layout from './components/Layout'
import { ErrorState, Loading, ToastHost } from './components/ui'
import './index.css'
import { Announcer } from './lib/a11y'
import { ThemeProvider, useMe } from './lib/session'
import Login from './pages/Login'
import { registerServiceWorker } from './pwa/register'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const Assessments = lazy(() => import('./pages/Assessments'))
const Workspace = lazy(() => import('./pages/Workspace'))
const Results = lazy(() => import('./pages/Results'))
const Review = lazy(() => import('./pages/Review'))
const Skills = lazy(() => import('./pages/Skills'))
const Benchmarks = lazy(() => import('./pages/Benchmarks'))
const Labs = lazy(() => import('./pages/Labs'))
const Settings = lazy(() => import('./pages/Settings'))
const Study = lazy(() => import('./pages/Study'))
const Report = lazy(() => import('./pages/Report'))

function App() {
  const me = useMe()
  if (me.isPending) return <div className="grid h-full place-items-center text-muted" role="status">Starting ZainSim…</div>
  if (me.isError) return <main className="mx-auto mt-24 max-w-lg"><ErrorState error={new Error('The ZainSim server is not responding. Run Start-ZainSim.command and try again.')} retry={() => me.refetch()} /></main>
  if (!me.data) return <Login />
  return <Suspense fallback={<div className="p-8"><Loading /></div>}><Routes>
    <Route path="/attempt/:id" element={<Workspace />} />
    <Route element={<Layout />}>
      <Route path="/" element={<Dashboard />} /><Route path="/assessments" element={<Assessments />} /><Route path="/results/:id" element={<Results />} /><Route path="/review/:id/:pos" element={<Review />} />
      <Route path="/skills" element={<Skills />} /><Route path="/benchmarks" element={<Benchmarks />} /><Route path="/labs" element={<Labs />} /><Route path="/settings" element={<Settings />} />
      <Route path="/study" element={<Study />} /><Route path="/report" element={<Report />} />
    </Route><Route path="*" element={<Navigate to="/" replace />} /></Routes></Suspense>
}
const qc = new QueryClient({ defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } } })
createRoot(document.getElementById('root')!).render(<StrictMode><QueryClientProvider client={qc}><ThemeProvider><Announcer><ToastHost><BrowserRouter><App /></BrowserRouter></ToastHost></Announcer></ThemeProvider></QueryClientProvider></StrictMode>)
registerServiceWorker()
