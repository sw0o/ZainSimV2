import { describe, expect, it } from 'vitest'
import { CERT_PASS, reviewSet, scaled, sections } from './cert'

describe('certification simulation', () => {
  it('scales scores to 300-1000', () => {
    expect(scaled(0)).toBe(300); expect(scaled(100)).toBe(1000); expect(scaled(null)).toBe(300); expect(scaled(120)).toBe(1000)
    expect(scaled(75)).toBe(825); expect(scaled(75) >= CERT_PASS).toBe(true); expect(scaled(74.9) >= CERT_PASS).toBe(false)
  })
  it('groups domains into blueprint sections weighted by item count', () => {
    const s = sections([{ domain: 'fund', n: 10, mastery: 80 }, { domain: 'sub', n: 30, mastery: 60 }, { domain: 'ospf', n: 5, mastery: 100 }])
    expect(s.map((x) => [x.name, x.n, x.score])).toEqual([['Network Fundamentals', 40, 65], ['Network Access', 0, null], ['IP Connectivity', 5, 100]])
  })
  it('builds review loops', () => {
    const items = [
      { pos: 1, answered: true, complete: true, flagged: true, visited: true },
      { pos: 2, answered: true, complete: false, flagged: false, visited: true },
      { pos: 3, answered: false, complete: false, flagged: false, visited: false },
    ]
    expect(reviewSet(items, 'all')).toEqual([1, 2, 3]); expect(reviewSet(items, 'incomplete')).toEqual([2, 3]); expect(reviewSet(items, 'flagged')).toEqual([1])
  })
})
