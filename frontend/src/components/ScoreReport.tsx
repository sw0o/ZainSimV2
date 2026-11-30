import { CERT_MAX, CERT_MIN, CERT_PASS, scaled, sections } from '../lib/cert'
import { date, dur } from '../lib/format'
import { useMe } from '../lib/session'
import { cx } from './ui'

/** Score report for the certification simulation, laid out like a certification result sheet.
 *  It is ZainSim's practice report and says so; it is not a Cisco or Pearson VUE document. */
export default function ScoreReport({ a, n }: { a: any; n: any }) {
  const me = useMe().data
  const score = scaled(n.technical), pass = score >= CERT_PASS
  const rows = sections(n.domains ?? [])
  const mark = (v: number) => `${(100 * (v - CERT_MIN)) / (CERT_MAX - CERT_MIN)}%`
  return <section className="card rise mb-5 overflow-hidden" aria-label="Score report" data-testid="score-report">
    <header className="flex flex-wrap items-baseline justify-between gap-2 border-b border-line bg-inset px-6 py-4">
      <div><div className="text-xs font-semibold tracking-[0.08em] text-muted uppercase">ZainSim certification simulation</div><h2 className="text-lg font-semibold">Examination Score Report</h2></div>
      <div className="text-right text-[13px] text-ink2">{me && <div>Candidate: <span className="font-medium text-ink">{me.display_name || me.username}</span></div>}<div>{a.title}, {date(a.submitted_at)}</div></div>
    </header>
    <div className="grid gap-8 px-6 py-6 lg:grid-cols-[minmax(280px,1fr)_1.4fr]">
      <div>
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
          <dt className="text-muted">Exam</dt><dd>CCNA 200-301 practice simulation (Assessment 1 scope)</dd>
          <dt className="text-muted">Passing score</dt><dd className="tnum">{CERT_PASS}</dd>
          <dt className="text-muted">Your score</dt><dd className="tnum text-2xl leading-7 font-semibold">{score}</dd>
          <dt className="text-muted">Grade</dt><dd><span className={cx('rounded-md px-2.5 py-0.5 text-sm font-bold tracking-wide', pass ? 'bg-ok-soft text-ok' : 'bg-err-soft text-err')} data-testid="grade">{pass ? 'PASS' : 'FAIL'}</span></dd>
          <dt className="text-muted">Time used</dt><dd className="tnum">{dur(n.elapsed_seconds)} of {dur(a.duration_s)}{a.status === 'expired' && ', ended by the clock'}</dd>
          <dt className="text-muted">Items</dt><dd className="tnum">{n.answered} of {n.n} answered</dd>
        </dl>
        <div className="mt-6" aria-hidden>
          <div className="relative h-3 rounded-full bg-inset"><div className={cx('h-3 rounded-full', pass ? 'bg-ok' : 'bg-err')} style={{ width: mark(score) }} /><div className="absolute -top-1 h-5 w-0.5 bg-ink" style={{ left: mark(CERT_PASS) }} /></div>
          <div className="tnum relative mt-1.5 h-4 text-xs text-muted"><span className="absolute left-0">{CERT_MIN}</span><span className="absolute -translate-x-1/2 whitespace-nowrap" style={{ left: mark(CERT_PASS) }}>Passing {CERT_PASS}</span><span className="absolute right-0">{CERT_MAX}</span></div>
        </div>
      </div>
      <div>
        <h3 className="mb-3 text-sm font-semibold">Section performance</h3>
        <table className="w-full text-sm"><thead><tr className="text-left text-muted"><th className="pb-2 font-medium">Section</th><th className="pb-2 text-right font-medium">Items</th><th className="pb-2 pl-4 font-medium">Score</th></tr></thead>
          <tbody>{rows.map((r) => <tr key={r.id} className="border-t border-line"><td className="py-2.5">{r.id}.0 {r.name}</td><td className="tnum text-right text-ink2">{r.n || '-'}</td>
            <td className="py-2.5 pl-4">{r.score == null ? <span className="text-muted">Not in this exam</span> : <div className="flex items-center gap-3"><div className="h-2 flex-1 rounded-full bg-inset"><div className="h-2 rounded-full bg-primary" style={{ width: `${r.score}%` }} /></div><span className="tnum w-12 text-right">{r.score.toFixed(0)}%</span></div>}</td></tr>)}</tbody></table>
        <p className="mt-3 text-xs text-muted">Sections follow the CCNA 200-301 exam topics covered by Assessment 1. Section scores are difficulty-adjusted mastery for the items in that section. Security Fundamentals, IP Services and Automation are outside this scope.</p>
      </div>
    </div>
    <footer className="border-t border-line px-6 py-3 text-xs text-muted">This is a ZainSim practice report. It is not a Cisco or Pearson VUE document. Cisco does not publish its passing score or how results are scaled; {CERT_PASS} on a {CERT_MIN}-{CERT_MAX} scale is ZainSim's practice target, and the score is your technical score mapped onto that scale.</footer>
  </section>
}
