/** Certification simulation: score scaling and section grouping.
 *  ZainSim's own practice model. Cisco does not publish how CCNA results are scaled or what the passing score is. */
export const CERT_MIN = 300
export const CERT_MAX = 1000
/** Practice target, not an official Cisco figure. */
export const CERT_PASS = 825

/** Exam-topic sections of the CCNA 200-301 blueprint covered by Assessment 1 (notes pages 1-204), and the ZainSim domains in each. */
export const CERT_SECTIONS: { id: string; name: string; domains: string[] }[] = [
  { id: '1', name: 'Network Fundamentals', domains: ['fund', 'ios', 'ip', 'sub', 'l4'] },
  { id: '2', name: 'Network Access', domains: ['eth', 'vlan', 'ivr', 'stp', 'ec'] },
  { id: '3', name: 'IP Connectivity', domains: ['rt', 'dyn', 'ospf', 'fhrp'] },
]

/** Map a 0-100 score to the 300-1000 report scale. */
export function scaled(pct: number | null | undefined): number {
  const p = Math.max(0, Math.min(100, pct ?? 0))
  return Math.round(CERT_MIN + ((CERT_MAX - CERT_MIN) * p) / 100)
}

export type SectionRow = { id: string; name: string; n: number; score: number | null }
/** Per-section score: domain mastery weighted by the number of items in each domain. Sections with no items get null. */
export function sections(domains: { domain: string; n: number; mastery: number }[]): SectionRow[] {
  return CERT_SECTIONS.map((s) => {
    const rows = domains.filter((d) => s.domains.includes(d.domain) && d.n > 0)
    const n = rows.reduce((a, d) => a + d.n, 0)
    return { id: s.id, name: s.name, n, score: n ? Math.round((10 * rows.reduce((a, d) => a + d.mastery * d.n, 0)) / n) / 10 : null }
  })
}

export type ReviewItem = { pos: number; answered: boolean; complete: boolean; flagged: boolean; visited: boolean }
export const incomplete = (i: ReviewItem) => !i.answered || !i.complete
/** Positions for the review loops on the review screen. */
export function reviewSet(items: ReviewItem[], which: 'all' | 'incomplete' | 'flagged'): number[] {
  return items.filter((i) => which === 'all' || (which === 'flagged' ? i.flagged : incomplete(i))).map((i) => i.pos)
}
