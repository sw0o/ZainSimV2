import { useQuery, useQueryClient } from '@tanstack/react-query'
import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api } from './api'

type User = { id: number; username: string; display_name: string }
export function useMe() { return useQuery<User | null>({ queryKey: ['me'], queryFn: () => api<User>('/auth/me').catch((e) => { if (e.status === 401) return null; throw e }), staleTime: Infinity, retry: 1 }) }
export function useLogout() { const qc = useQueryClient(); return async () => { await api('/auth/logout', { method: 'POST' }); qc.clear(); location.assign('/') } }

const Ctx = createContext<{ theme: 'dark' | 'light'; toggle: () => void }>({ theme: 'dark', toggle: () => {} })
export const useTheme = () => useContext(Ctx)
export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, set] = useState<'dark' | 'light'>(() => (document.documentElement.dataset.theme as any) || 'dark')
  useEffect(() => { document.documentElement.dataset.theme = theme; try { localStorage.setItem('zainsim-theme', theme) } catch { /* private mode */ } }, [theme])
  return <Ctx.Provider value={{ theme, toggle: () => { const h = document.documentElement; h.classList.add('theme-fade'); setTimeout(() => h.classList.remove('theme-fade'), 400); set((t) => (t === 'dark' ? 'light' : 'dark')) } }}>{children}</Ctx.Provider>
}
