import { describe as d, expect, it } from 'vitest'
import { clock, describe as words, dur, pages, pct } from './format'

d('format', () => {
  it('formats clocks', () => { expect(clock(14400)).toBe('4:00:00'); expect(clock(59.9)).toBe('00:59'); expect(clock(-4)).toBe('00:00') })
  it('formats durations and percentages', () => { expect(dur(45)).toBe('45 s'); expect(dur(3900)).toBe('1 h 5 min'); expect(dur(null)).toBe('n/a'); expect(pct(84.96, 1)).toBe('85.0%'); expect(pct(null)).toBe('n/a') })
  it('formats page ranges', () => expect(pages([[3, 3], [109, 126]])).toBe('3, 109-126'))
  it('describes answers', () => {
    expect(words({ body: { options: [{ id: 'a', text: 'SW1' }] } }, { selected: ['a'] })).toBe('SW1')
    expect(words({ type: 'dnd', body: { mode: 'classify', items: [{ id: 'i', text: 'RIP' }], targets: [{ id: 't', text: 'DV' }] } }, { map: { i: 't' } })).toBe('RIP → DV')
    expect(words({ body: {} }, null)).toBe('No answer')
  })
})
