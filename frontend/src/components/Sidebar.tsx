import { BookOpen, Calculator, ClipboardCheck, GraduationCap, Info, MessageSquareText } from 'lucide-react'
import { motion } from 'framer-motion'
import type { DocumentStatus, Health } from '../types/api'

export type View = 'ask' | 'study' | 'attendance' | 'document' | 'tests' | 'about'

const items = [
  { id: 'ask', label: 'Ask', icon: MessageSquareText },
  { id: 'study', label: 'Academic help', icon: GraduationCap },
  { id: 'attendance', label: 'Attendance calculator', icon: Calculator },
  { id: 'document', label: 'Document', icon: BookOpen },
  { id: 'tests', label: 'Test results', icon: ClipboardCheck },
  { id: 'about', label: 'How it works', icon: Info },
] as const

interface Props { view: View; onView: (v: View) => void; health: Health | null; document: DocumentStatus | null; offline: boolean }

export function Sidebar({ view, onView, health, document, offline }: Props) {
  const ready = !offline && health?.status === 'ok'
  const status = offline ? 'Server offline' : !health ? 'Connecting' : health.llm.ready ? 'Ready' : 'Model unavailable'
  return (
    <nav aria-label="Main" className="flex shrink-0 items-center gap-1 bg-navy px-3 py-2 text-paper md:w-64 md:flex-col md:items-stretch md:gap-0.5 md:border-r md:border-white/8 md:px-4 md:py-6">
      <div className="mr-auto md:mb-7 md:mr-0">
        <div className="rounded-lg bg-white px-2 py-1.5 md:rounded-2xl md:px-4 md:py-3.5">
          <img src="/klh-logo.png" alt="KLH, Deemed to be University" width={720} height={249} className="h-7 w-auto md:h-auto md:w-full" />
        </div>
        <div className="hidden md:mt-5 md:block md:px-1">
          <p className="text-lg font-semibold leading-tight">KLH Rules AI</p>
          <p className="whitespace-nowrap text-[13px] text-mist">Academic Intelligence Assistant</p>
        </div>
      </div>
      {items.map(({ id, label, icon: Icon }) => (
        <button key={id} onClick={() => onView(id)} aria-current={view === id ? 'page' : undefined} title={label}
          className={`relative flex h-11 items-center gap-3 rounded-lg px-2.5 text-[15px] transition-colors sm:px-3 ${id === 'document' ? 'md:mt-6' : ''} ${view === id ? 'font-medium text-white' : 'text-slate-300 hover:bg-white/5 hover:text-white'}`}>
          {view === id && <motion.span layoutId="active" transition={{ duration: 0.22, ease: 'easeOut' }} className="absolute inset-0 rounded-xl bg-white/10 ring-1 ring-white/10" />}
          <Icon size={19} className={`relative ${view === id ? 'text-gold' : 'text-mist'}`} /><span className="relative hidden md:inline">{label}</span>
        </button>
      ))}
      <div className="hidden text-sm md:mt-auto md:block md:px-3">
        <p className="flex items-center gap-2 font-medium">
          <span className={`h-2 w-2 rounded-full ${ready ? 'bg-emerald-400' : 'bg-amber-400'}`} />{status}
        </p>
        {document && <p className="mt-2 break-words leading-relaxed text-mist">{document.document}<br />{document.pages} {document.pages === 1 ? 'page' : 'pages'}, {document.chunks} passages</p>}
        {health && <p className="mt-1 text-mist">{health.llm.model}</p>}
      </div>
    </nav>
  )
}
