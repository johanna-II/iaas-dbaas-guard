import Link from 'next/link'

export default function Footer() {
  return (
    <footer className="mt-auto border-t border-line">
      <div className="container-wide flex flex-col gap-4 py-8 text-sm text-fg-secondary md:flex-row md:items-center md:justify-between">
        <p className="max-w-xl">
          <span className="font-serif text-base text-fg">IaaS DBaaS Guard.</span>{' '}
          Server Pre-QA harness for an IaaS VM that depends on a DBaaS instance. Mock-only public UI: Tempest API checks, then goss guest checks. Stack: Python 3.12 harness, Flask and Worker mock APIs, Next.js UI. Docker live and GCP live stay on the CLI.
        </p>
        <nav aria-label="Footer" className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <Link href="/scenarios" className="hover:text-fg">
            Scenarios
          </Link>
          <Link href="/quality" className="hover:text-fg">
            Quality
          </Link>
          <Link href="/docs" className="hover:text-fg">
            Docs
          </Link>
          <a
            href="https://github.com/johanna-II/iaas-dbaas-guard"
            target="_blank"
            rel="noopener noreferrer"
            className="hover:text-fg"
          >
            GitHub
          </a>
          <span className="font-mono text-xs text-fg-muted">MIT</span>
        </nav>
      </div>
    </footer>
  )
}
