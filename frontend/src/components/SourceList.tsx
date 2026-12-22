import { pageImage } from '../services/api'
import type { Citation } from '../types/api'

interface Props { citations: Citation[]; activeId?: string; onOpen: (c: Citation) => void }

const pages = (c: Citation) =>
  `PDF page ${c.pdf_pages.join(', ')}${c.printed_pages.length ? ` (printed ${c.printed_pages.join(', ')})` : ''}`

/** One card per source, each with a view of the cited part of the page. */
export function SourceList({ citations, activeId, onOpen }: Props) {
  return (
    <section className="mt-8">
      <h3 className="mb-3 font-semibold">Sources</h3>
      <ul className="grid gap-4 sm:grid-cols-2">
        {citations.map((c) => {
          const box = c.segments[0]?.bbox
          return (
            <li key={c.chunk_id}>
              <button onClick={() => onOpen(c)}
                className={`group flex h-full w-full flex-col overflow-hidden rounded-2xl bg-white text-left shadow-panel transition-all hover:-translate-y-0.5 hover:shadow-lift ${activeId === c.chunk_id ? 'ring-2 ring-gold' : 'ring-1 ring-line'}`}>
                <span className="relative block h-28 w-full shrink-0 overflow-hidden border-b border-line bg-white" aria-hidden="true">
                  <img src={pageImage(c.document_id, c.pdf_pages[0])} alt="" loading="lazy" className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                    style={{ objectPosition: `0 ${box ? Math.min(100, ((box[1] + box[3]) / 2) * 100) : 0}%` }} />
                  <span className="absolute left-3 top-3 flex h-6 w-6 items-center justify-center rounded-md bg-gold text-sm font-semibold text-navy shadow">{c.marker}</span>
                </span>
                <span className="flex flex-1 flex-col p-4">
                  <span className="font-semibold leading-snug">{c.section}{c.subsection && <span className="font-normal text-soft"> / {c.subsection}</span>}</span>
                  <span className="mt-1 line-clamp-2 whitespace-pre-line text-[15px] leading-relaxed text-soft">{c.excerpt}</span>
                  <span className="mt-auto pt-3 text-sm font-medium text-gold-ink">{pages(c)}</span>
                </span>
              </button>
            </li>
          )
        })}
      </ul>
    </section>
  )
}
