export const TYPE: Record<string, string> = { single: 'Single answer', multi: 'Multiple answer', dnd: 'Drag and drop', dropdown: 'Dropdown', exhibit: 'Exhibit analysis', config: 'Configuration', troubleshoot: 'Troubleshooting', lab: 'Full lab' }
export const CATEGORY: Record<string, string> = { knowledge: 'Knowledge and analysis', configuration: 'Configuration', troubleshooting: 'Troubleshooting', labs: 'Full labs' }
export const PRACTICAL = ['config', 'troubleshoot', 'lab']

export function clock(s: number) {
  s = Math.max(0, Math.floor(s))
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60
  return (h ? h + ':' : '') + String(m).padStart(2, '0') + ':' + String(x).padStart(2, '0')
}
export function dur(s: number | null | undefined) {
  if (s == null) return 'n/a'
  if (s < 60) return Math.round(s) + ' s'
  const h = Math.floor(s / 3600), m = Math.round((s % 3600) / 60)
  return h ? `${h} h ${m} min` : `${m} min`
}
export const pct = (v: number | null | undefined, d = 0) => (v == null ? 'n/a' : v.toFixed(d) + '%')
export const date = (t: number | null) => (t ? new Date(t * 1000).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : '')
export const pages = (p: number[][]) => p.map(([a, b]) => (a === b ? `${a}` : `${a}-${b}`)).join(', ')

const EVENT: Record<string, string> = { opened: 'Opened', revisited: 'Revisited', first_answer: 'First answer', answer_changed: 'Answer changed', answer_cleared: 'Answer cleared', flagged: 'Flagged', unflagged: 'Unflagged', marked_not_sure: 'Marked Not Sure', unmarked_not_sure: 'Not Sure removed', confidence_submitted: 'Confidence', hint_accessed: 'Hint accessed', lab_opened: 'Lab opened', cli_command: 'CLI command', lab_checked: 'Lab checked', lab_reset: 'Lab reset', answer_submitted: 'Answer submitted', timeout: 'Time expired', first_interaction: 'First interaction', blur: 'Left the window', focus: 'Returned to the window' }
export const eventName = (t: string) => EVENT[t] ?? t

/** Describe an answer value in words, using the public question body. */
export function describe(q: any, v: any): string {
  if (!v) return 'No answer'
  const b = q.body
  const name = (arr: any[], id: string) => arr.find((x) => x.id === id)?.text ?? id
  if (b.options) return v.selected?.length ? v.selected.map((s: string) => name(b.options, s)).join(' | ') : 'No answer'
  if (b.mode === 'order') return v.order?.length ? v.order.map((s: string, i: number) => `${i + 1}. ${name(b.items, s)}`).join('  ') : 'No answer'
  if (q.type === 'dnd') return Object.keys(v.map ?? {}).length ? Object.entries(v.map).map(([k, t]) => `${name(b.items, k)} → ${name(b.targets, t as string)}`).join('; ') : 'No answer'
  if (q.type === 'dropdown') return Object.keys(v.blanks ?? {}).length ? Object.values(v.blanks).join(' | ') : 'No answer'
  if (q.type === 'troubleshoot') return v.cause ? name(b.causes, v.cause) + (v.explanation ? `: ${v.explanation}` : '') : 'No cause selected'
  if (q.type === 'lab') return b.doc_fields.map((f: any) => `${f.label} ${v.doc?.[f.id] || '(blank)'}`).join('; ')
  return v.notes || 'Work done in the lab'
}
export const LABEL_TONE: Record<string, string> = { Mastered: 'ok', Developing: 'info', 'Conceptual Gap': 'err', 'Application Gap': 'err', 'Troubleshooting Gap': 'err', 'Speed Issue': 'warn', 'High-Confidence Error': 'warn', 'Insufficient Evidence': 'mute', 'Needs Retest': 'warn' }

/** "1 day" / "2 days": pick the word that fits the count. */
export const plural = (n: number, one: string, many = one + 's') => (n === 1 ? one : many)
/** Name of the shortcut modifier key: Option on Apple keyboards, Alt elsewhere. */
export const MOD = typeof navigator !== 'undefined' && /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent) ? 'Option' : 'Alt'
