import { motion } from 'framer-motion'
import { ExternalLink, X } from 'lucide-react'
import { useEffect, useState } from 'react'
import { pdfLink } from '../services/api'
import type { Citation } from '../types/api'
import { PageView } from './PageView'

export function EvidencePanel({ citation, onClose }: { citation: Citation; onClose: () => void }) {
  const [chosen, setChosen] = useState({ id: citation.chunk_id, page: citation.pdf_pages[0] })
  const page = chosen.id === citation.chunk_id ? chosen.page : citation.pdf_pages[0]
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <motion.aside
      initial={{ x: 32, opacity: 0 }} animate={{ x: 0, opacity: 1 }} exit={{ x: 32, opacity: 0 }}
      transition={{ duration: 0.2 }}
      aria-label="Source evidence"
      className="fixed inset-0 z-30 flex flex-col border-l border-line bg-white lg:static lg:z-auto lg:w-[44%] lg:max-w-[640px] lg:shrink-0"
    >
      <header className="flex items-start gap-3 border-b border-line px-5 py-4">
        <div className="min-w-0 flex-1">
          <h2 className="font-semibold">{citation.section}</h2>
          {citation.subsection && <p className="text-sm text-soft">{citation.subsection}</p>}
          <p className="mt-0.5 text-sm text-soft">{citation.document}</p>
        </div>
        <a href={pdfLink(citation.document_id, page)} target="_blank" rel="noreferrer" title="Open the PDF at this page" aria-label="Open the PDF at this page"
          className="rounded-md p-2 text-soft hover:bg-paper hover:text-ink"><ExternalLink size={18} /></a>
        <button onClick={onClose} title="Close" aria-label="Close source" className="rounded-md p-2 text-soft hover:bg-paper hover:text-ink"><X size={18} /></button>
      </header>
      <div className="flex max-h-24 flex-wrap items-center gap-2 overflow-y-auto border-b border-line px-5 py-2 text-sm">
        {citation.pdf_pages.map((p, i) => (
          <button key={p} onClick={() => setChosen({ id: citation.chunk_id, page: p })} aria-pressed={p === page}
            className={`rounded-md px-2.5 py-1 ${p === page ? 'bg-gold-wash font-medium text-gold-ink' : 'text-soft hover:bg-paper'}`}>
            PDF page {p} {citation.printed_pages.length > 0 && <span className="opacity-80">(printed {citation.printed_pages[i]})</span>}
          </button>
        ))}
      </div>
      <div className="flex-1 overflow-y-auto bg-paper p-5">
        <PageView doc={citation.document_id} page={page} highlight={citation.segments.find((s) => s.page === page)} />
      </div>
    </motion.aside>
  )
}
