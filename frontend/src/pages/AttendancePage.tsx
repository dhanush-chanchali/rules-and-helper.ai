import { AnimatePresence } from 'framer-motion'
import { useCallback, useEffect, useState } from 'react'
import { EvidencePanel } from '../components/EvidencePanel'
import { PageHeader } from '../components/PageHeader'
import { api } from '../services/api'
import { calculate } from '../services/attendance'
import type { AttendanceLimits, Citation, DocumentStatus } from '../types/api'

type Entry = { attended: string; conducted: string }
const EMPTY: Entry = { attended: '', conducted: '' }
const whole = (text: string) => /^\d{1,4}$/.test(text)

function problemWith(name: string, { attended, conducted }: Entry) {
  if (!attended && !conducted) return ''
  if (!attended || !conducted) return `${name}: fill in both boxes.`
  if (!whole(attended) || !whole(conducted)) return `${name}: enter whole numbers.`
  return Number(attended) > Number(conducted) ? `${name}: attended cannot be more than conducted.` : ''
}

export function AttendancePage({ document }: { document: DocumentStatus }) {
  const [limits, setLimits] = useState<AttendanceLimits | null>(null)
  const [error, setError] = useState('')
  const [entries, setEntries] = useState<Record<string, Entry>>({})
  const [source, setSource] = useState<Citation | null>(null)
  const close = useCallback(() => setSource(null), [])

  useEffect(() => { api.attendance(document.id).then(setLimits, (e: Error) => setError(e.message)) }, [document.id])

  // A document that gives no weights gets one row, where every class counts the same.
  const weights = Object.entries(limits?.weights?.value ?? { Classes: 1 })
  const entry = (name: string) => entries[name] ?? EMPTY
  const problem = weights.map(([name]) => problemWith(name, entry(name))).find(Boolean) ?? ''
  // All components count, so there is no result until every row is filled in. 0 / 0 means the course has none.
  const complete = !problem && weights.every(([name]) => entry(name).conducted !== '')
  const used = !complete ? [] : weights
    .map(([name, weight]) => ({ name, weight, attended: Number(entry(name).attended), conducted: Number(entry(name).conducted) }))
    .filter((c) => c.conducted > 0)
  const minimum = limits?.minimum.value ?? 0
  const result = limits && used.length > 0 ? calculate(used, minimum) : null
  const condonation = limits?.condonation?.value
  const onlyRounded = result && !result.meets && result.overall >= minimum
  const kinds = used.length > 1 ? 'classes of any one kind' : 'classes'
  const canMiss = result?.meets && result.steps.some((s) => s.classes > 0)

  const box = (name: string, key: keyof Entry) => (
    <input type="text" inputMode="numeric" maxLength={4} placeholder="0" aria-label={`${name} ${key}`} value={entry(name)[key]}
      onChange={(e) => setEntries({ ...entries, [name]: { ...entry(name), [key]: e.target.value.trim() } })}
      className="h-12 w-20 rounded-xl bg-paper text-center text-lg font-medium tabular-nums outline-none ring-1 ring-line placeholder:text-mist focus:bg-white focus:ring-2 focus:ring-gold sm:w-24" />
  )
  const link = (label: string, c: Citation) => (
    <button onClick={() => setSource(c)} className="text-left text-gold-ink underline underline-offset-2 hover:text-ink">
      {label}: {c.section}, PDF page {c.pdf_pages.join(', ')}
    </button>
  )

  return (
    <div className="flex min-h-0 flex-1">
      <div className="min-w-0 flex-1 overflow-y-auto">
        <div className="mx-auto max-w-6xl px-5 py-10 sm:px-10">
          <PageHeader title="Attendance calculator">Enter your classes for one course to see your overall attendance and what to do next.</PageHeader>
          {error && <p role="alert" className="mt-4 text-red-700">{error}</p>}
          {limits && (
            <>
              <div className={`mt-8 grid items-stretch gap-6 ${source ? '' : 'xl:grid-cols-2'}`}>
                <section className="rounded-3xl bg-white p-5 shadow-panel ring-1 ring-line sm:p-7">
                  <div className="grid grid-cols-[1fr_auto_auto_auto] items-center gap-x-2.5 sm:gap-x-3">
                    <span /><span className="text-center text-sm text-soft">Attended</span><span /><span className="text-center text-sm text-soft">Conducted</span>
                    {weights.map(([name, weight]) => (
                      <div key={name} className="col-span-4 grid grid-cols-subgrid items-center border-b border-line py-3">
                        <span className="text-lg">{name}{limits.weights && <span className="ml-1.5 whitespace-nowrap text-[15px] text-soft">× {weight}</span>}</span>
                        {box(name, 'attended')}<span className="text-soft">/</span>{box(name, 'conducted')}
                      </div>
                    ))}
                  </div>
                  <dl className="tabular-nums">
                    {limits.weights && (
                      <div className="flex items-baseline justify-between border-b border-line py-4 text-lg">
                        <dt>Weighted total</dt><dd className="font-semibold">{result ? `${result.attended} / ${result.conducted}` : '–'}</dd>
                      </div>
                    )}
                    <div className="flex items-baseline justify-between pt-4 text-lg">
                      <dt>Overall{result && <span className="ml-2 text-[15px] text-soft">{result.exact.toFixed(2)}% rounded up</span>}</dt>
                      <dd className="font-semibold">{result ? `${result.overall}%` : '–'}</dd>
                    </div>
                  </dl>
                  {problem && <p role="alert" className="mt-4 text-[15px] text-red-700">{problem}</p>}
                </section>

                <section aria-live="polite" aria-label="Result" className="stage flex flex-col justify-center rounded-3xl p-6 sm:p-9">
                  {result ? (
                    <>
                      <p className="font-serif text-7xl leading-none tabular-nums sm:text-8xl">{result.overall}%</p>
                      <div className="relative mb-11 mt-7" aria-hidden="true">
                        <div className="h-3 overflow-hidden rounded-full bg-white/15">
                          <div className={`h-full rounded-full transition-[width] duration-500 ${result.meets ? 'bg-emerald-400' : 'bg-gold'}`} style={{ width: `${result.exact}%` }} />
                        </div>
                        <div className="absolute -top-1.5 h-6 w-0.5 bg-white" style={{ left: `${minimum}%` }} />
                        <p className="absolute top-6 -translate-x-1/2 whitespace-nowrap text-sm text-slate-300" style={{ left: `${Math.min(minimum, 84)}%` }}>{minimum}% needed</p>
                      </div>
                      <p className="text-xl font-semibold leading-snug">
                        {onlyRounded ? `You reach ${minimum}% only after rounding up. To reach it exactly, attend this many ${kinds} in a row:`
                          : !result.meets ? `To reach ${minimum}%, attend this many ${kinds} in a row:`
                            : canMiss ? `You can miss this many ${kinds} and stay at ${minimum}% or above:`
                              : `You meet the ${minimum}% minimum, but missing the next class would take you below it.`}
                      </p>
                      {(!result.meets || canMiss) && (
                        <dl className="mt-4 flex flex-wrap gap-x-9 gap-y-3">
                          {result.steps.map((s) => (
                            <div key={s.name}><dd className="text-3xl font-semibold tabular-nums">{s.classes}</dd><dt className="text-[15px] text-slate-300">{s.name}</dt></div>
                          ))}
                        </dl>
                      )}
                      {!result.meets && !onlyRounded && condonation && (
                        <p className="mt-5 leading-relaxed text-slate-300">
                          {result.overall >= minimum - condonation
                            ? `You are within the ${condonation}% that can be condoned. Condonation has conditions and is not automatic, so read the rule below.`
                            : `You are more than ${condonation}% below the minimum, which is beyond the normal condonation limit. Read the rule below.`}
                        </p>
                      )}
                    </>
                  ) : (
                    <>
                      <p className="font-serif text-7xl leading-none tabular-nums text-gold sm:text-8xl">{minimum}%</p>
                      <p className="mt-6 text-xl font-semibold">is the attendance you need.</p>
                      <p className="mt-2 leading-relaxed text-slate-300">{limits.weights ? 'Fill in every row to see your result. If your course has no classes of one kind, enter 0 / 0.' : 'Fill in your classes to see your result.'}</p>
                    </>
                  )}
                </section>
              </div>
              <div className="mt-7 flex flex-col items-start gap-2 text-[15px]">
                {link('Minimum attendance', limits.minimum.source)}
                {limits.condonation && link('Condonation', limits.condonation.source)}
                {limits.weights ? link('Weights', limits.weights.source)
                  : <p className="text-soft">This document gives no weights for lectures, practicals or other classes, so every class counts the same.</p>}
              </div>
            </>
          )}
        </div>
      </div>
      <AnimatePresence>{source && <EvidencePanel key="evidence" citation={source} onClose={close} />}</AnimatePresence>
    </div>
  )
}
