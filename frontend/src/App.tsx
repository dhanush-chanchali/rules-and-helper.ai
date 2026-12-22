import { useEffect, useState } from 'react'
import { Sidebar, type View } from './components/Sidebar'
import { useChat } from './hooks/useChat'
import { useLibrary } from './hooks/useLibrary'
import { useSummary } from './hooks/useSummary'
import { useSystem } from './hooks/useSystem'
import { AboutPage } from './pages/AboutPage'
import { AskPage } from './pages/AskPage'
import { AttendancePage } from './pages/AttendancePage'
import { DocumentPage } from './pages/DocumentPage'
import { StudyPage } from './pages/StudyPage'
import { TestsPage } from './pages/TestsPage'

const VIEWS: View[] = ['ask', 'study', 'attendance', 'document', 'tests', 'about']
const fromHash = (): View => VIEWS.find((v) => v === window.location.hash.slice(1)) ?? 'ask'

export default function App() {
  const [view, setView] = useState<View>(fromHash)
  const { health, offline } = useSystem()
  const library = useLibrary('rules', offline)
  const document = library.current
  const chat = useChat(document?.id ?? 'official')
  const { clear } = chat

  // A conversation belongs to one document.
  useEffect(() => clear(), [document?.id, clear])

  const studyLibrary = useLibrary('study', offline)
  const studyId = studyLibrary.current?.id ?? ''
  const studyChat = useChat(studyId)
  const { clear: clearStudy } = studyChat
  const summary = useSummary(studyId, view === 'study')
  useEffect(() => clearStudy(), [studyId, clearStudy])

  useEffect(() => {
    const onHash = () => setView(fromHash())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  return (
    <div className="flex h-full flex-col md:flex-row">
      <Sidebar view={view} onView={(v) => { window.location.hash = v }} health={health} document={(view === 'study' && studyLibrary.current) || document} offline={offline} />
      <main key={view} className="view flex min-h-0 min-w-0 flex-1 flex-col">
        {view === 'ask' && <AskPage chat={chat} health={health} library={library} />}
        {view === 'study' && <StudyPage library={studyLibrary} chat={studyChat} summary={summary} health={health} />}
        {view === 'attendance' && document && <AttendancePage key={document.id} document={document} />}
        {view === 'document' && <DocumentPage key={document?.id} document={document} />}
        {view === 'tests' && <TestsPage />}
        {view === 'about' && <AboutPage document={document} health={health} />}
      </main>
    </div>
  )
}
