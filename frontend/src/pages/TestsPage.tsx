import { Check, Play, X } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { Answer } from '../components/Answer'
import { PageHeader } from '../components/PageHeader'
import { api } from '../services/api'
import type { EvalResult, EvalScope, EvalState } from '../types/api'

const percent = (v: number | null) => (v === null ? 'n/a' : `${Math.round(v * 100)}%`)
const cited = (r: EvalResult) => [...new Set(r.citations.flatMap((c) => c.pdf_pages))].sort((a, b) => a - b).join(', ') || 'none'

export function TestsPage() {
  const [state, setState] = useState<EvalState | null>(null)
  const [error, setError] = useState('')
  const [scope, setScope] = useState<EvalScope>('official')
  const [open, setOpen] = useState<string | null>(null)

  const load = useCallback(() => api.evaluation().then((s) => { setState(s); setError('') }, (e: Error) => setError(e.message)), [])
  useEffect(() => { load() }, [load])
  const running = state?.running ?? false
  useEffect(() => {
    if (!running) return
    const timer = setInterval(load, 1500)
    return () => clearInterval(timer)
  }, [running, load])

  const start = () => api.startEvaluation(scope).then(setState, (e: Error) => setError(e.message))
  const report = state?.reports[scope]
  const s = report?.summary

  return (
    <div className="flex-1 overflow-y-auto">
      <div className="mx-auto max-w-5xl px-5 py-10 sm:px-10">
        <PageHeader title="Test results">Each test asks the live assistant a question, then checks its facts and cited pages.</PageHeader>

        <div className="mt-6 flex flex-wrap items-center gap-3">
          <div className="flex rounded-xl bg-white p-1 text-sm shadow-panel ring-1 ring-line">
            {(['official', 'all'] as const).map((x) => (
              <button key={x} onClick={() => { setScope(x); setOpen(null) }} aria-pressed={scope === x}
                className={`rounded-lg px-3.5 py-2 ${scope === x ? 'bg-navy text-white' : 'text-soft hover:text-ink'}`}>
                {x === 'official' ? '10 official queries' : 'Full suite'}
              </button>
            ))}
          </div>
          <button onClick={start} disabled={running} className="inline-flex items-center gap-2 rounded-xl bg-gold px-5 py-3 text-sm font-semibold text-navy hover:brightness-95 disabled:opacity-50">
            <Play size={15} fill="currentColor" />{running ? `Running ${state?.done} of ${state?.total}` : 'Run now'}
          </button>
          {report && <span className="text-sm text-soft">Last run {new Date(report.finished_at).toLocaleString()} with {report.model}</span>}
        </div>
        {running && (
          <div className="mt-4 h-1 overflow-hidden rounded bg-line">
            <div className="h-full bg-gold transition-all" style={{ width: `${((state?.done ?? 0) / (state?.total || 1)) * 100}%` }} />
          </div>
        )}
        {(error || state?.error) && <p role="alert" className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{error || state?.error}</p>}

        {s && report ? (
          <>
            <div className="mt-6 flex flex-col gap-8 stage rounded-3xl p-6 sm:p-8 lg:flex-row lg:items-center lg:gap-14">
              <p className="shrink-0"><span className="block font-serif text-7xl leading-none tabular-nums">{s.passed}<span className="text-mist">/{s.total}</span></span><span className="mt-2 block text-slate-300">tests passed</span></p>
              <dl className={`grid flex-1 grid-cols-2 gap-x-6 gap-y-5 ${s.out_of_scope_rejection === null ? 'sm:grid-cols-4' : 'sm:grid-cols-3'}`}>
                {([
                  ['Facts found', percent(s.fact_coverage)], ['Pages cited', percent(s.citation_coverage)],
                  ['Citation precision', percent(s.citation_precision)],
                  s.out_of_scope_rejection !== null && ['Off-topic refused', percent(s.out_of_scope_rejection)],
                  s.median_latency_ms !== null && ['Typical answer time', `${(s.median_latency_ms / 1000).toFixed(1)} s`],
                ].filter(Boolean) as string[][]).map(([label, value]) => (
                  <div key={label}><dd className="text-2xl font-semibold tabular-nums">{value}</dd><dt className="mt-0.5 text-sm text-slate-300">{label}</dt></div>
                ))}
              </dl>
            </div>
            <div className="mt-6 overflow-x-auto rounded-2xl bg-white px-5 py-2 shadow-panel ring-1 ring-line">
              <table className="w-full min-w-[640px] text-left text-[15px]">
                <thead className="text-soft"><tr className="border-b border-line">
                  {['Test', 'Question', 'Expected page', 'Cited', 'Time', 'Result'].map((h) => <th key={h} className="whitespace-nowrap py-3 pr-5 text-sm font-medium">{h}</th>)}
                </tr></thead>
                <tbody>
                  {report.results.map((r) => [
                    <tr key={r.id} className="border-b border-line align-top last:border-0">
                      <td className="whitespace-nowrap py-3.5 pr-5 tabular-nums text-soft">{r.id}</td>
                      <td className="py-3.5 pr-5"><button className="text-left hover:text-gold-ink hover:underline" aria-expanded={open === r.id} onClick={() => setOpen(open === r.id ? null : r.id)}>{r.question}</button></td>
                      <td className="whitespace-nowrap py-3.5 pr-5">{r.expected_pages.map((g) => g.join(' or ')).join(' + ') || 'not in document'}</td>
                      <td className="whitespace-nowrap py-3.5 pr-5 tabular-nums">{cited(r)}</td>
                      <td className="whitespace-nowrap py-3.5 pr-5 tabular-nums">{(r.latency_ms / 1000).toFixed(1)} s</td>
                      <td className="py-3.5"><span className={`inline-flex items-center gap-1 font-medium ${r.passed ? 'text-emerald-700' : 'text-red-700'}`}>{r.passed ? <Check size={16} /> : <X size={16} />}{r.passed ? 'Pass' : 'Fail'}</span></td>
                    </tr>,
                    open === r.id && (
                      <tr key={`${r.id}-answer`} className="border-b border-line bg-paper"><td /><td colSpan={5} className="py-4 pr-4">
                        <Answer text={r.answer} />
                        {r.facts_missing.length > 0 && <p className="mt-2 text-red-700">Missing: {r.facts_missing.join(', ')}</p>}
                        {r.forbidden_found.length > 0 && <p className="mt-2 text-red-700">Wrong: {r.forbidden_found.join(', ')}</p>}
                      </td></tr>
                    ),
                  ])}
                </tbody>
              </table>
            </div>
          </>
        ) : (
          state && !running && <p className="mt-8 text-soft">No results yet. Press Run now to test the assistant.</p>
        )}
      </div>
    </div>
  )
}
