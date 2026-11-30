import { describe, expect, it } from 'vitest'
import { dueIn, level, weeks } from './study'

describe('study helpers', () => {
  it('scales heatmap level against the goal', () => {
    expect(level(0, 20)).toBe(0)
    expect(level(1, 20)).toBe(1)
    expect(level(6, 20)).toBe(2)
    expect(level(12, 20)).toBe(3)
    expect(level(25, 20)).toBe(4)
  })
  it('splits days into weeks', () => {
    expect(weeks([1, 2, 3, 4, 5, 6, 7, 8]).map((w) => w.length)).toEqual([7, 1])
  })
  it('describes due dates', () => {
    const now = Date.now() / 1000
    expect(dueIn(null)).toBe('retired')
    expect(dueIn(now - 5)).toBe('now')
    expect(dueIn(now + 86400)).toBe('tomorrow')
    expect(dueIn(now + 3 * 86400)).toBe('in 3 days')
  })
})
