import { AnimatePresence, motion } from 'framer-motion'
import { ArrowLeft, ArrowRight } from 'lucide-react'
import { useEffect, useState, type MouseEvent } from 'react'
import { api } from '../services/api'
import type { Citation, DocumentStatus } from '../types/api'
import { PageView } from './PageView'

const TILT = { rotateY: -16, rotateX: 5 }
const EASE = [0.2, 0.8, 0.2, 1] as const
const VISIBLE = 3
const arrow = 'flex h-8 w-8 items-center justify-center rounded-lg text-gold-ink transition-colors hover:bg-gold-wash'

const AT_BACK = { opacity: 0, x: 132, y: -60, z: -270, filter: 'brightness(0.4)', ...TILT }
const AT_LEFT = { opacity: 0, x: -140, y: 30, z: 0, filter: 'brightness(1)', rotateY: -34, rotateX: 5 }
// Going forward, the front page leaves to the left; going back, it returns from there.
const page3d = {
  enter: (direction: number) => (direction > 0 ? AT_BACK : AT_LEFT),
  leave: (direction: number) => ({ ...(direction > 0 ? AT_LEFT : AT_BACK), transition: { duration: 0.35, ease: 'easeIn' as const } }),
}
const onLeftHalf = (e: MouseEvent) => {
  const box = e.currentTarget.getBoundingClientRect()
  return e.clientX < box.left + box.width / 2
}

/** A stack of real pages, each with one of its rules marked. Click the left side to go back, the right side to go on. */
export function RulePreview({ document }: { document: DocumentStatus }) {
  const [rules, setRules] = useState<Citation[] | null>(null)
  const [{ front, direction }, setPlace] = useState({ front: 0, direction: 1 })
  useEffect(() => { api.highlights(document.id).then(setRules, () => setRules([])) }, [document.id])

  if (!rules) return <div className="hidden w-[44%] shrink-0 xl:block" />
  const rule: Citation | undefined = rules[front]
  const stack = Array.from({ length: Math.min(VISIBLE, rules.length) }, (_, depth) => ({ depth, index: (front + depth) % rules.length }))
  const move = (by: 1 | -1) => setPlace((p) => ({ front: (p.front + by + rules.length) % rules.length, direction: by }))

  return (
    <aside aria-label="Example rules" className="relative hidden w-[44%] shrink-0 flex-col items-center justify-center gap-9 overflow-hidden pt-8 xl:flex">
      <div className="relative aspect-[595/842] w-[min(66%,calc((100vh-19rem)*0.7))] shrink-0" style={{ perspective: 1800 }}>
        {rules.length === 0 && (
          <motion.div className="absolute inset-0 shadow-[0_40px_80px_-20px_rgb(0_0_0/0.7)]" initial={{ opacity: 0, ...TILT }} animate={{ opacity: 1, ...TILT }}>
            <PageView doc={document.id} page={1} still />
          </motion.div>
        )}
        <AnimatePresence initial={false} custom={direction}>
          {stack.map(({ depth, index }) => {
            const page = rules[index].pdf_pages[0]
            return (
              <motion.div key={rules[index].chunk_id} aria-hidden={depth > 0}
                // The buttons below do the same for keyboards and screen readers.
                onClick={(e) => { if (rules.length > 1) move(depth === 0 && onLeftHalf(e) ? -1 : 1) }}
                onMouseMove={(e) => { e.currentTarget.style.cursor = rules.length < 2 ? '' : depth === 0 && onLeftHalf(e) ? 'w-resize' : 'e-resize' }}
                className="absolute inset-x-0 top-0 shadow-[0_40px_80px_-20px_rgb(0_0_0/0.7)]"
                style={{ zIndex: VISIBLE - depth }}
                custom={direction} variants={page3d} initial="enter" exit="leave"
                animate={{ opacity: 1, x: depth * 44, y: depth * -20, z: depth * -90, filter: `brightness(${depth ? 0.55 : 1})`, ...TILT }}
                transition={{ duration: 0.5, ease: EASE }}>
                <PageView doc={document.id} page={page} highlight={rules[index].segments[0]} still />
              </motion.div>
            )
          })}
        </AnimatePresence>
      </div>
        {rule && (
          <div className="relative z-10 w-[min(84%,30rem)] shrink-0 rounded-2xl bg-white px-5 py-4 text-left text-ink shadow-[0_20px_40px_-16px_rgb(0_0_0/0.6)]">
            <AnimatePresence mode="wait" initial={false}>
              <motion.span key={rule.chunk_id} className="block" aria-live="polite" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.18 }}>
                <span className="block text-sm font-medium text-gold-ink">{rule.section}</span>
                <span className="mt-1 line-clamp-3 min-h-[3lh] font-serif text-[1.1rem] leading-snug text-navy">{rule.excerpt}</span>
              </motion.span>
            </AnimatePresence>
            <span className="mt-2 flex items-center justify-between text-sm text-soft">
              <span>PDF page {rule.pdf_pages[0]}</span>
              {rules.length > 1 && (
                <span className="flex items-center gap-1 tabular-nums">
                  <button type="button" onClick={() => move(-1)} aria-label="Previous rule" className={arrow}><ArrowLeft size={17} /></button>
                  {front + 1} of {rules.length}
                  <button type="button" onClick={() => move(1)} aria-label="Next rule" className={arrow}><ArrowRight size={17} /></button>
                </span>
              )}
            </span>
          </div>
        )}
    </aside>
  )
}
