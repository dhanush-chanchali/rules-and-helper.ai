import { ChevronDown, FileText, FileUp, LoaderCircle, Trash2, Upload } from 'lucide-react'
import { useRef, useState, type ReactNode } from 'react'
import type { Library } from '../hooks/useLibrary'

interface UploadProps { library: Library; accept: string; className: string; children: ReactNode; label: string }

/** A button that opens the file chooser. */
function UploadButton({ library, accept, className, children, label }: UploadProps) {
  const input = useRef<HTMLInputElement>(null)
  return (
    <>
      <button type="button" disabled={!!library.uploading} onClick={() => input.current?.click()} aria-label={label} className={className}>{children}</button>
      <input ref={input} type="file" accept={accept} className="hidden" aria-label="Upload a file"
        onChange={(e) => { const file = e.target.files?.[0]; if (file) library.upload(file); e.target.value = '' }} />
    </>
  )
}

/** One row: which document is in use, and buttons to add or remove one. */
export function DocumentBar({ library, label, accept, action }: { library: Library; label: string; accept: string; action: string }) {
  const { documents, current, uploading, select, remove } = library
  const quiet = 'inline-flex h-9 shrink-0 items-center gap-2 rounded-lg px-3 text-sm font-medium text-soft transition-colors hover:bg-paper hover:text-ink disabled:opacity-60'
  return (
    <div className="flex items-center gap-1">
      <div className="relative min-w-0 flex-1 sm:max-w-xs">
        <FileText size={16} className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-gold-ink" />
        <select id="document" aria-label={label} title={label} value={current?.id ?? ''} onChange={(e) => select(e.target.value)} disabled={!!uploading}
          className="h-9 w-full appearance-none truncate rounded-lg bg-transparent pl-9 pr-8 text-sm font-medium transition-colors hover:bg-paper">
          {documents.map((d) => <option key={d.id} value={d.id}>{d.document}{d.official ? ' (official)' : ''}</option>)}
        </select>
        <ChevronDown size={15} className="pointer-events-none absolute right-2.5 top-1/2 -translate-y-1/2 text-soft" />
      </div>
      {current && !current.official && (
        <button type="button" onClick={() => { if (window.confirm(`Remove ${current.document}?`)) remove(current.id) }} aria-label="Remove this document" title="Remove this document"
          className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-soft transition-colors hover:bg-red-50 hover:text-red-700"><Trash2 size={16} /></button>
      )}
      <span className="ml-auto" />
      <UploadButton library={library} accept={accept} label={action} className={quiet}>
        {uploading ? <LoaderCircle size={16} className="animate-spin text-gold-ink" /> : <Upload size={16} />}
        <span className="hidden sm:inline">{uploading ? 'Reading the file' : action}</span>
      </UploadButton>
    </div>
  )
}

/** The large box shown when there is no document yet. */
export function UploadBox({ library, accept, title, hint }: { library: Library; accept: string; title: string; hint: string }) {
  return (
    <UploadButton library={library} accept={accept} label={title}
      className="group flex w-full flex-col items-center rounded-3xl border-2 border-dashed border-white/25 bg-white/5 px-6 py-16 text-center transition-colors hover:border-gold hover:bg-white/8">
      <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gold text-navy transition-transform group-hover:-translate-y-0.5">
        {library.uploading ? <LoaderCircle size={26} className="animate-spin" /> : <FileUp size={26} />}
      </span>
      <span className="mt-6 text-xl font-semibold text-white">{library.uploading ? `Reading ${library.uploading}` : title}</span>
      <span className="mt-1.5 text-slate-300">{hint}</span>
    </UploadButton>
  )
}

/** Problems and warnings about the selected document. */
export function DocumentNotes({ library, onDark }: { library: Library; onDark?: boolean }) {
  const { current, error } = library
  const note = 'mt-2 px-1 text-sm'
  const [bad, warn, plain] = onDark ? ['text-red-300', 'text-amber-200', 'text-slate-300'] : ['text-red-700', 'text-amber-800', 'text-soft']
  return (
    <>
      {error && <p role="alert" className={`${note} ${bad}`}>{error}</p>}
      {current && current.unread_pages.length > 0 && (
        <p className={`${note} ${warn}`}>Some images could not be fully read on page {current.unread_pages.join(', ')}. Check those pages yourself.</p>
      )}
      {current && current.ocr_pages.length > 0 && (
        <p className={`${note} ${plain}`}>Text on page {current.ocr_pages.join(', ')} was read from images and may contain small mistakes.</p>
      )}
      {current && current.skipped_images > 0 && (
        <p className={`${note} ${warn}`}>{current.skipped_images} {current.skipped_images === 1 ? 'picture was' : 'pictures were'} left out of this Word file. Save it as a PDF and upload that to include them.</p>
      )}
    </>
  )
}

/** Lets a file be dropped anywhere on the page. */
export function DropArea({ library, text, children }: { library: Library; text: string; children: ReactNode }) {
  const [over, setOver] = useState(false)
  const hasFiles = (e: React.DragEvent) => e.dataTransfer.types.includes('Files')
  return (
    <div className="relative flex min-h-0 flex-1"
      onDragOver={(e) => { if (hasFiles(e)) { e.preventDefault(); setOver(true) } }}
      onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setOver(false) }}
      onDrop={(e) => { if (!hasFiles(e)) return; e.preventDefault(); setOver(false); const file = e.dataTransfer.files[0]; if (file && !library.uploading) library.upload(file) }}>
      {children}
      {over && (
        <div className="pointer-events-none absolute inset-3 z-40 flex items-center justify-center rounded-2xl border-2 border-dashed border-gold bg-white/95 text-xl font-semibold text-navy">
          <FileUp size={24} className="mr-3 text-gold-ink" />{text}
        </div>
      )}
    </div>
  )
}
