import { PageHeader } from '../components/PageHeader'
import type { DocumentStatus, Health } from '../types/api'

const steps = [
  ['Read', 'The PDF is read page by page. Section headings, bullets and tables are recognised from the layout, and every passage keeps its page and position.'],
  ['Search', 'Your question, and each part of it, is searched by meaning and by keyword. The two result lists are merged.'],
  ['Rank', 'A second model reads the question next to each passage and keeps the best. The rest of a matching section is added, so exceptions are not missed.'],
  ['Answer', 'The language model receives only those passages. If they do not contain the answer, it has to say so.'],
  ['Check', 'Citations that point to nothing are removed. Numbers that do not appear in the cited passages trigger a rewrite, then a warning.'],
]

export function AboutPage({ document, health }: { document: DocumentStatus | null; health: Health | null }) {
  const rows = [
    ['Source document', document?.document], ['Pages indexed', document?.pages], ['Passages indexed', document?.chunks],
    ['Sections', document?.sections], ['Embedding model', document?.embedding_model], ['Reranking model', document?.reranker_model],
    ['Language model', health && `${health.llm.model} via ${health.llm.provider}`],
    ['Status', health && (health.llm.ready ? 'Ready' : health.llm.problem)],
    ['Document fingerprint', document?.sha256.slice(0, 16)],
  ]
  return (
    <div className="flex-1 overflow-y-auto">
      <div className="mx-auto max-w-4xl px-5 py-10 sm:px-10">
        <PageHeader title="How it works">Answers come only from the document you select. The official regulations are the default.</PageHeader>
        <ol className="mt-8 divide-y divide-line rounded-2xl bg-white px-6 shadow-panel ring-1 ring-line sm:px-8">
          {steps.map(([title, text], i) => (
            <li key={title} className="flex gap-5 py-5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-navy font-semibold text-gold">{i + 1}</span>
              <div><h2 className="font-semibold">{title}</h2><p className="mt-1 leading-relaxed text-soft">{text}</p></div>
            </li>
          ))}
        </ol>
        <h2 className="mt-12 font-serif text-2xl text-navy">System status</h2>
        <dl className="mt-4 divide-y divide-line rounded-2xl bg-white px-6 text-[15px] shadow-panel ring-1 ring-line sm:px-8">
          {rows.map(([label, value]) => (
            <div key={label} className="flex justify-between gap-6 py-3.5"><dt className="text-soft">{label}</dt><dd className="break-all text-right">{value ?? 'Unavailable'}</dd></div>
          ))}
        </dl>
        <p className="mt-6 text-sm text-soft">This assistant explains the regulations. For decisions about your own case, confirm with your mentor or the office of the Dean Academics.</p>
      </div>
    </div>
  )
}
