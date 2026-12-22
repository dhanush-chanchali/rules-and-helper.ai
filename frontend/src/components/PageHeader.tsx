import type { ReactNode } from 'react'

export function PageHeader({ title, children }: { title: string; children: ReactNode }) {
  return (
    <header>
      <h1 className="font-serif text-[2.6rem] leading-[1.05] tracking-tight sm:text-5xl text-navy">{title}</h1>
      <p className="mt-3 max-w-2xl text-lg leading-relaxed text-soft">{children}</p>
    </header>
  )
}
