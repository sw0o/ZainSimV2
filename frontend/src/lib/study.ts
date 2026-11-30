import { useState } from 'react'

/** Daily goal, in answered questions. Kept in this browser only: it is a preference, not a result. */
const KEY = 'zainsim.dailyGoal'
export const DEFAULT_GOAL = 20
export function useGoal(): [number, (n: number) => void] {
  const [g, set] = useState(() => { try { const v = Number(localStorage.getItem(KEY)); return v >= 1 && v <= 500 ? Math.round(v) : DEFAULT_GOAL } catch { return DEFAULT_GOAL } })
  return [g, (n: number) => { const v = Math.max(1, Math.min(500, Math.round(n) || DEFAULT_GOAL)); set(v); try { localStorage.setItem(KEY, String(v)) } catch { /* private window */ } }]
}

/** Heatmap level 0-4 relative to the daily goal. */
export function level(answered: number, goal: number) {
  if (!answered) return 0
  const r = answered / goal
  return r >= 1 ? 4 : r >= 0.6 ? 3 : r >= 0.3 ? 2 : 1
}

/** Split days (starting on a Sunday) into week columns. */
export function weeks<T>(days: T[]): T[][] {
  const out: T[][] = []
  for (let i = 0; i < days.length; i += 7) out.push(days.slice(i, i + 7))
  return out
}

export const BOX_NAME = ['Relearn', '1 day', '3 days', '1 week', '16 days', '35 days']
export const dueIn = (t: number | null) => {
  if (t == null) return 'retired'
  const s = t - Date.now() / 1000
  if (s <= 0) return 'now'
  const d = Math.round(s / 86400)
  return d < 1 ? 'today' : d === 1 ? 'tomorrow' : `in ${d} days`
}
