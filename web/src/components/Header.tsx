'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useEffect, useState } from 'react'
import { fetchHealth } from '@/lib/api'

const NAV = [
  { href: '/', label: 'Playground' },
  { href: '/scenarios', label: 'Scenarios' },
  { href: '/quality', label: 'Quality' },
  { href: '/api-reference', label: 'API' },
  { href: '/docs', label: 'Docs' },
] as const

export default function Header() {
  const pathname = usePathname() ?? '/'
  const [health, setHealth] = useState<'ok' | 'down' | 'pending'>('pending')

  useEffect(() => {
    fetchHealth()
      .then(() => setHealth('ok'))
      .catch(() => setHealth('down'))
  }, [])

  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface/90 backdrop-blur">
      <div className="container-wide flex h-14 items-center gap-4">
        <Link href="/" className="flex items-baseline gap-2">
          <span className="flex h-7 w-7 items-center justify-center rounded-md bg-ink font-mono text-[11px] text-ink-contrast">
            dg
          </span>
          <span className="font-serif text-lg">DBaaS Guard</span>
          <span className="hidden font-mono text-[11px] text-fg-muted sm:inline">iaas mock bench</span>
        </Link>
        <nav className="ml-4 hidden items-center gap-2 md:flex">
          {NAV.map((item) => {
            const active = item.href === '/' ? pathname === '/' : pathname.startsWith(item.href)
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`rounded-md px-2 py-1 text-sm ${active ? 'bg-sunken text-fg' : 'text-fg-secondary'}`}
              >
                {item.label}
              </Link>
            )
          })}
        </nav>
        <span className={`ml-auto ${health === 'ok' ? 'badge-success' : health === 'down' ? 'badge-danger' : 'badge-neutral'}`}>
          api {health}
        </span>
      </div>
    </header>
  )
}
