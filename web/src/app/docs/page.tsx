import type { ReactNode } from 'react'
import Link from 'next/link'

const TOC = [
  ['strategy', 'Test strategy'],
  ['architecture', 'Architecture'],
  ['stack', 'Stack'],
  ['honesty', 'Mock vs live / honesty'],
  ['local', 'Run locally'],
] as const

const LAYERS = [
  ['Unit', 'tests/unit', 'pytest', 'Lifecycle rail, engines, mock Tempest oracle, mock goss oracle, CLI, store'],
  ['Integration', 'tests/integration', 'pytest + Flask mock', 'HTTP mock API, GuardClient cycle, scenarios, OpenAPI served'],
  ['Contracts', 'tests/contracts', 'pytest', 'OpenAPI paths exist on Flask and the Worker; public spec matches docs'],
  ['Performance', 'tests/performance', 'pytest', 'In-process Flask latency budgets for health, create, poll, and runs'],
  ['Security', 'tests/security', 'pytest', 'PEM/secret scans, redaction, rejected bad engine strings'],
  ['Live', 'tests/live', 'pytest + Docker/GCP', 'Docker live postgres cycle, plus GCP live when SSH settings exist. Default CI skips this layer'],
] as const

const STACK = [
  ['Harness', 'Python 3.12, requests, PyYAML, paramiko'],
  ['Local mock API', 'Flask, flask-cors'],
  ['Web UI', 'Next.js 16, React 19, TypeScript, Tailwind CSS v4'],
  ['Edge mock API', 'Cloudflare Workers, Hono, Wrangler'],
  ['Catalogs', 'Tempest YAML, goss YAML, static engine table'],
  ['Quality', 'pytest, ruff, mypy, ESLint, bandit, detect-secrets'],
] as const

const MODES = [
  ['Mock', 'CLI, Flask, Worker, web', 'Simulated IaaS/DBaaS state. Tempest catalog keyed by scenario. Goss spec evaluated against mock state. Labeled mock-simulated.'],
  ['Docker live', 'CLI --mode live --target docker', 'sshd VM plus PostgreSQL or MySQL. Real goss over SSH. Tempest skipped. Docker is a goss stand-in.'],
  ['GCP live', 'CLI --mode live --target gcp', 'Existing IaaS VM. Localhost PostgreSQL stand-in. Real goss over SSH covering every resource type. serve stays on localhost. Tempest skipped. Cleanup leaves the VM running. The public UI shows a recorded sample with VM names masked on Quality.'],
  ['Live Tempest', 'CLI tempest-preflight', 'Reports whether a tempest binary and OS_* credentials exist. Does not start Tempest or create resources.'],
  ['OCI', 'Deferred', 'This release creates no cloud account or resource.'],
] as const

function Section({
  id,
  index,
  title,
  children,
}: Readonly<{ id: string; index: number; title: string; children: ReactNode }>) {
  return (
    <section id={id} aria-labelledby={`${id}-heading`} className="scroll-mt-24 border-t border-line pt-8">
      <p className="eyebrow">§{String(index).padStart(2, '0')}</p>
      <h2 id={`${id}-heading`} className="mt-1 mb-4 text-2xl">
        {title}
      </h2>
      {children}
    </section>
  )
}

export default function DocsPage() {
  return (
    <div className="container-wide grid grid-cols-1 gap-10 py-8 lg:grid-cols-[200px_minmax(0,1fr)]">
      <nav aria-label="On this page" className="hidden lg:block">
        <div className="sticky top-24">
          <p className="eyebrow mb-3">On this page</p>
          <ol className="space-y-2 text-sm">
            {TOC.map(([id, label], i) => (
              <li key={id}>
                <a href={`#${id}`} className="text-fg-secondary hover:text-fg">
                  <span className="num mr-2 text-fg-muted">{String(i + 1).padStart(2, '0')}</span>
                  {label}
                </a>
              </li>
            ))}
          </ol>
        </div>
      </nav>

      <div className="min-w-0 max-w-4xl space-y-10">
        <header>
          <p className="eyebrow">§ Docs</p>
          <h1 className="mt-1 text-3xl md:text-4xl">Documentation</h1>
          <p className="mt-3 max-w-2xl text-sm text-fg-secondary">
            This project is a QA platform for an IaaS VM that depends on a DBaaS instance. Tempest covers the API and
            control plane. goss covers the guest after the dependency exists. The interesting part is how those lanes are
            pinned down: catalogs as oracles, a six-step rail, and honesty labels on every mock result. The Server Pre-QA
            strategy, suites, pass criteria, and referenced quality rules are on the{' '}
            <Link href="/quality" className="link">
              Quality
            </Link>{' '}
            page.
          </p>
        </header>

        <Section id="strategy" index={1} title="Test strategy">
          <p className="mb-4 text-sm text-fg-secondary">
            Six pytest layers, each answering a different question about the harness. The Server Pre-QA strategy and
            collected counts live on the{' '}
            <Link href="/quality" className="link">
              Quality
            </Link>{' '}
            page. That inventory is a checked-in snapshot, not a live CI badge.
          </p>
          <div className="panel overflow-x-auto">
            <table className="data-table">
              <caption className="sr-only">Test layers</caption>
              <thead>
                <tr>
                  <th scope="col">Layer</th>
                  <th scope="col">Tooling</th>
                  <th scope="col">What it pins down</th>
                </tr>
              </thead>
              <tbody>
                {LAYERS.map(([layer, path, tool, what]) => (
                  <tr key={layer}>
                    <td>
                      <span className="font-medium">{layer}</span>
                      <div className="font-mono text-[11px] text-fg-muted">{path}</div>
                    </td>
                    <td className="whitespace-nowrap text-sm">{tool}</td>
                    <td className="text-sm text-fg-secondary">{what}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <h3 className="mt-6 mb-2 text-lg">Oracles</h3>
          <ol className="list-decimal space-y-1.5 pl-5 text-sm text-fg-secondary">
            <li>
              <strong className="text-fg">Tempest catalog</strong>:{' '}
              <span className="font-mono text-[13px]">specs/tempest/catalog.yaml</span>. Mock evaluation keys off the
              scenario. <span className="font-mono text-[13px]">tempest-fail</span> fails{' '}
              <span className="font-mono text-[13px]">identity.issue_token</span>. The simulator does not call{' '}
              <span className="font-mono text-[13px]">POST /api/identity/tokens</span>.
            </li>
            <li>
              <strong className="text-fg">goss specs</strong>:{' '}
              <span className="font-mono text-[13px]">specs/goss/postgres.yaml</span> and{' '}
              <span className="font-mono text-[13px]">mysql.yaml</span>. Mock goss evaluates those checks against mock
              DBaaS and VM state. Docker live runs the same files with the real goss binary. GCP live runs{' '}
              <span className="font-mono text-[13px]">specs/goss/gcp-postgres.yaml</span> and a{' '}
              <span className="font-mono text-[13px]">gossfile</span> include.
            </li>
            <li>
              <strong className="text-fg">Engine table</strong>: five static IDs plus legacy aliases in{' '}
              <span className="font-mono text-[13px]">src/guard/engines.py</span>.
            </li>
          </ol>
          <p className="mt-3 text-sm text-fg-secondary">
            Default CI runs unit, integration, contracts, security, and performance in mock mode, plus frontend
            type-check, lint, and build. Worker behavior, web e2e, and live Tempest stay outside that gate.
          </p>
        </Section>

        <Section id="architecture" index={2} title="Architecture">
          <pre className="code-block text-[12px] leading-relaxed" aria-label="Architecture diagram">{`Browser ── Next.js mock UI (Vercel)
   │
   │  POST /api/runs  +  X-Mock-Scenario
   ▼
Cloudflare Worker mock API
   https://guard-api.janetheglory.workers.dev

CLI mock:  run_cycle() ── InProcessClient ── Python Store
                      └─ GuardClient ────── Flask or Worker HTTP

CLI live:  run_cycle() ── run_docker_cycle ── Compose + SSH + goss
                      └─ run_gcp_cycle ──── existing VM + SSH + goss
                                           Tempest skipped`}</pre>
          <ul className="mt-4 space-y-1.5 text-sm text-fg-secondary">
            <li>
              The pattern is mode-dispatched lifecycle with client adapters and catalogs. Engines are a static table.
            </li>
            <li>
              Mock rail: tempest-api → create-dbaas → wait-stable → find-vm → goss-validate → cleanup.
            </li>
            <li>
              Docker live and GCP live use their own adapters. Compose or an existing VM, SSH, and real goss do not fit
              the mock DBaaS state machine.
            </li>
            <li>
              Three mock control planes exist: Python in-process, Flask HTTP, and Worker TypeScript. Route contracts are
              tested. Payload parity across the three planes is a known drift risk.
            </li>
          </ul>
        </Section>

        <Section id="stack" index={3} title="Stack">
          <div className="panel overflow-x-auto">
            <table className="data-table">
              <caption className="sr-only">Technology stack</caption>
              <thead>
                <tr>
                  <th scope="col">Layer</th>
                  <th scope="col">Technologies</th>
                </tr>
              </thead>
              <tbody>
                {STACK.map(([layer, tech]) => (
                  <tr key={layer}>
                    <th scope="row" className="whitespace-nowrap font-medium">
                      {layer}
                    </th>
                    <td className="text-sm text-fg-secondary">{tech}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="mt-3 text-sm text-fg-secondary">
            Locked versions, the runtime map, and deployed vs local-only surfaces are in the repository file{' '}
            <span className="font-mono text-[13px]">docs/STACK.md</span>.
          </p>
        </Section>

        <Section id="honesty" index={4} title="Mock vs live / honesty">
          <div className="panel overflow-x-auto">
            <table className="data-table">
              <caption className="sr-only">Execution modes and what each one actually runs</caption>
              <thead>
                <tr>
                  <th scope="col">Mode</th>
                  <th scope="col">Where</th>
                  <th scope="col">What actually runs</th>
                </tr>
              </thead>
              <tbody>
                {MODES.map(([mode, where, what]) => (
                  <tr key={mode}>
                    <th scope="row">{mode}</th>
                    <td>{where}</td>
                    <td className="text-sm text-fg-secondary">{what}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <ul className="mt-4 list-disc space-y-1.5 pl-5 text-sm text-fg-secondary">
            <li>Web and Worker are mock-only. They do not open SSH, run goss, run Tempest, or call OpenStack.</li>
            <li>A mock Tempest result is labeled mock-simulated and is not a real Tempest cloud run.</li>
            <li>Mock goss is labeled mock-simulated and is not real goss over SSH.</li>
            <li>
              The recorded GCP live goss sample, with VM names masked, is on the{' '}
              <Link href="/quality#live-sample-heading" className="link">
                Quality
              </Link>{' '}
              page. The public UI does not open SSH.
            </li>
            <li>
              Standalone mock endpoints <span className="font-mono text-[13px]">POST /api/identity/tokens</span> and{' '}
              <span className="font-mono text-[13px]">GET /api/network</span> exist. Mock Tempest validation keys off the
              scenario and does not call those paths.
            </li>
            <li>
              Payloads carry <span className="font-mono text-[13px]">simulated</span>,{' '}
              <span className="font-mono text-[13px]">cloud: false</span>, and{' '}
              <span className="font-mono text-[13px]">ssh: false</span> on mock results.
            </li>
          </ul>
        </Section>

        <Section id="local" index={5} title="Run locally">
          <pre className="code-block text-[12px]">{`# Mock CLI cycle
$env:PYTHONPATH = "src"
python -m pip install -r requirements.txt
python -m guard run --mode mock

# Flask mock API (default :5000)
python -m mock_server.run_server
python -m guard run --mode mock --base-url http://127.0.0.1:5000

# Pytest (same layers as CI)
python -m pytest tests/unit tests/integration tests/contracts tests/security tests/performance --mode mock

# Web preview
cd web
npm install
$env:NEXT_PUBLIC_API_URL = "http://127.0.0.1:5000"
npm run dev

# Docker live goss stand-in
python -m guard run --mode live --target docker --engine postgres-public

# GCP live guest sample (existing VM)
$env:GUARD_GCP_HOST = "<vm-external-ip>"
$env:GUARD_GCP_USER = "<ssh-user>"
python -m guard run --mode live --target gcp --engine postgres-public --timeout 180
python -m guard tempest-preflight`}</pre>
          <p className="mt-4 text-sm text-fg-secondary">
            Source:{' '}
            <a
              href="https://github.com/johanna-II/iaas-dbaas-guard"
              target="_blank"
              rel="noopener noreferrer"
              className="link"
            >
              github.com/johanna-II/iaas-dbaas-guard
            </a>
            {' · '}
            <Link href="/api-reference" className="link">
              API reference
            </Link>
            {' · '}
            <Link href="/quality" className="link">
              Quality
            </Link>
          </p>
        </Section>
      </div>
    </div>
  )
}
