import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'

interface Props { text: string; onCite?: (marker: number) => void }

/** Renders the answer, turning [1] markers into buttons once the sources are known. */
export function Answer({ text, onCite }: Props) {
  const linked = text.replace(/\[(\d+)\]/g, onCite ? '[$1](#source-$1)' : '')
  return (
    <div className="answer">
      <Markdown
        remarkPlugins={[remarkGfm]}
        components={{
          a: ({ href, children }) => {
            const marker = Number(/^#source-(\d+)$/.exec(href ?? '')?.[1])
            if (!marker) return <>{children}</>
            return (
              <button onClick={() => onCite?.(marker)} aria-label={`Show source ${marker}`}
                className="mx-0.5 inline-flex h-[1.35em] min-w-[1.35em] items-center justify-center rounded bg-gold-wash px-1 align-[0.1em] text-[0.75em] font-semibold text-gold-ink hover:bg-gold hover:text-navy">
                {marker}
              </button>
            )
          },
        }}
      >
        {linked}
      </Markdown>
    </div>
  )
}
