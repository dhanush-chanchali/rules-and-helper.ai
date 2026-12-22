import { useEffect, useRef } from 'react'
import { pageImage } from '../services/api'
import type { Segment } from '../types/api'

/** A real page of the PDF, with the cited area marked. */
export function PageView({ doc, page, highlight, still }: { doc: string; page: number; highlight?: Segment; still?: boolean }) {
  const mark = useRef<HTMLDivElement>(null)
  // Braces matter: newer browsers return a promise here, which React would treat as a cleanup function.
  const reveal = () => { if (!still) mark.current?.scrollIntoView({ block: 'center', behavior: 'smooth' }) }
  useEffect(reveal, [page, highlight, still])

  const box = highlight?.bbox
  return (
    <div className="relative min-h-40 overflow-hidden rounded-sm bg-white shadow-md ring-1 ring-black/5">
      <img src={pageImage(doc, page)} alt={`PDF page ${page}`} className="block w-full" onLoad={reveal} />
      {box && (
        <div
          ref={mark}
          className="pointer-events-none absolute rounded-sm bg-gold/25 ring-2 ring-gold mix-blend-multiply"
          style={{
            left: `${box[0] * 100 - 1}%`, top: `${box[1] * 100 - 0.4}%`,
            width: `${(box[2] - box[0]) * 100 + 2}%`, height: `${(box[3] - box[1]) * 100 + 0.8}%`,
          }}
        />
      )}
    </div>
  )
}
