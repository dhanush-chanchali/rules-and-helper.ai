import { ChevronLeft, ChevronRight, ExternalLink } from 'lucide-react'
import { useEffect, useState } from 'react'
import { PageView } from '../components/PageView'
import { api, pdfLink } from '../services/api'
import type { DocumentStatus, SectionInfo } from '../types/api'

export function DocumentPage({ document }: { document: DocumentStatus | null }) {
  const [sections, setSections] = useState<SectionInfo[]>([])
  const [error, setError] = useState('')
  const [filter, setFilter] = useState('')
  const [page, setPage] = useState(1)
  const doc = document?.id
  const total = document?.pages ?? 1

  useEffect(() => { if (doc) api.sections(doc).then(setSections, (e: Error) => setError(e.message)) }, [doc])
  const shown = sections.filter((s) => s.section.toLowerCase().includes(filter.toLowerCase()))
  const step = 'rounded-md border border-line bg-white p-1.5 hover:border-mist disabled:opacity-40'

  return (
    <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
      <div className="flex max-h-60 shrink-0 flex-col border-b border-line bg-white p-5 lg:max-h-none lg:w-80 lg:border-b-0 lg:border-r">
        <h1 className="font-serif text-3xl tracking-tight text-navy">Document</h1>
        <p className="mt-1 break-words text-sm text-soft">{document?.document}</p>
        <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter sections" aria-label="Filter sections"
          className="mt-3 rounded-xl bg-paper px-3.5 py-2.5 outline-none ring-1 ring-line focus:ring-2 focus:ring-gold" />
        {error && <p role="alert" className="mt-3 text-sm text-red-700">{error}</p>}
        <ul className="mt-3 flex-1 overflow-y-auto text-[15px]">
          {shown.map((s) => (
            <li key={s.section}>
              <button onClick={() => setPage(s.first_page)}
                className={`flex w-full justify-between gap-3 rounded-md px-2.5 py-2 text-left ${s.first_page === page ? 'bg-gold-wash text-gold-ink' : 'hover:bg-paper'}`}>
                <span>{s.section}</span><span className="tabular-nums text-soft">{s.first_page}</span>
              </button>
            </li>
          ))}
          {!error && sections.length > 0 && shown.length === 0 && <li className="px-2 text-soft">No section matches.</li>}
        </ul>
      </div>
      <div className="min-h-0 flex-1 overflow-y-auto p-5">
        <div className="mx-auto max-w-3xl">
          <div className="mb-3 flex items-center gap-3 text-sm">
            <button className={step} onClick={() => setPage(page - 1)} disabled={page <= 1} aria-label="Previous page"><ChevronLeft size={18} /></button>
            <span className="whitespace-nowrap tabular-nums">PDF page {page} of {total} {document?.printed_offset != null && `(printed ${page + document.printed_offset})`}</span>
            <button className={step} onClick={() => setPage(page + 1)} disabled={page >= total} aria-label="Next page"><ChevronRight size={18} /></button>
            <a href={pdfLink(doc ?? 'official', page)} target="_blank" rel="noreferrer" className="ml-auto inline-flex items-center gap-1.5 text-soft hover:text-ink" aria-label="Open PDF"><span className="hidden sm:inline">Open PDF</span> <ExternalLink size={15} /></a>
          </div>
          {doc && <PageView doc={doc} page={page} />}
        </div>
      </div>
    </div>
  )
}
