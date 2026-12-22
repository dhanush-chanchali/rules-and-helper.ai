import { useCallback, useEffect, useState } from 'react'
import { api } from '../services/api'
import type { DocumentKind, DocumentStatus } from '../types/api'

/** The documents of one kind and which one is selected. For rules, the official one is the default. */
export function useLibrary(kind: DocumentKind, offline: boolean) {
  const key = kind === 'rules' ? 'klh-document' : 'klh-study-document'
  const [documents, setDocuments] = useState<DocumentStatus[]>([])
  const [selected, setSelected] = useState(() => localStorage.getItem(key) ?? '')
  const [uploading, setUploading] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    if (!offline) api.documents(kind).then(setDocuments, () => undefined)
  }, [kind, offline])

  const select = useCallback((id: string) => { localStorage.setItem(key, id); setSelected(id); setError('') }, [key])

  const upload = useCallback(async (file: File) => {
    setError('')
    setUploading(file.name)
    try {
      const added = await api.upload(file, kind)
      setDocuments(await api.documents(kind))
      select(added.id)
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setUploading('')
    }
  }, [kind, select])

  const remove = useCallback(async (id: string) => {
    try {
      await api.remove(id)
      select('')
      setDocuments(await api.documents(kind))
    } catch (e) {
      setError((e as Error).message)
    }
  }, [kind, select])

  const current = documents.find((d) => d.id === selected) ?? documents[0] ?? null
  return { documents, current, uploading, error, select, upload, remove }
}

export type Library = ReturnType<typeof useLibrary>
