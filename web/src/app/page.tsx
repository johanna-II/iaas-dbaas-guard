'use client'

import { FormEvent, useState, useSyncExternalStore } from 'react'
import Link from 'next/link'
import GossResult from '@/components/GossResult'
import { LiveGossSamplePointer } from '@/components/LiveGossSample'
import LaneBoard from '@/components/LaneBoard'
import LifecycleRail from '@/components/LifecycleRail'
import RunHistory from '@/components/RunHistory'
import TempestResult from '@/components/TempestResult'
import TopologyPanel from '@/components/TopologyPanel'
import { fetchRun, runScenario, type RunPayload } from '@/lib/api'
import { getServerHistory, readHistory, rememberRun, subscribeHistory } from '@/lib/history'
import { ENGINES, FLAVORS, REGIONS, type ScenarioId } from '@/lib/scenarios'

const SITE_MAP = [
  { href: '/', label: 'Bench', job: 'Run one mock ok cycle and read the rail.' },
  { href: '/scenarios', label: 'Scenarios', job: 'Run the eight named failure modes.' },
  { href: '/quality', label: 'Quality', job: 'Read the Server Pre-QA strategy, suites, pass criteria, and recorded live sample.' },
  { href: '/docs', label: 'Docs', job: 'Read architecture, oracles, and mock versus live paths.' },
] as const

export default function HomePage() {
  const [engine, setEngine] = useState('postgres-public')
  const [region, setRegion] = useState('kr')
  const [flavor, setFlavor] = useState('db.small')
  const [busy, setBusy] = useState(false)
  const [activeScenario, setActiveScenario] = useState<ScenarioId>('ok')
  const [result, setResult] = useState<RunPayload | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [liveMessage, setLiveMessage] = useState('Idle. Default action runs the ok cycle.')
  const history = useSyncExternalStore(subscribeHistory, readHistory, getServerHistory)
  const visibleResult = result ?? history[0]?.payload ?? null

  async function execute(scenario: ScenarioId) {
    setBusy(true)
    setActiveScenario(scenario)
    setError(null)
    setLiveMessage(`Running ${scenario} cycle`)
    try {
      const { payload } = await runScenario({ engine, region, scenario, flavor })
      setResult(payload)
      rememberRun(payload)
      if (payload.ok) {
        setLiveMessage(`Cycle ${scenario} passed. runId ${payload.runId ?? 'n/a'}`)
      } else {
        setLiveMessage(`Cycle ${scenario} failed. ${payload.error || 'see lifecycle rail'}`)
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : 'request failed'
      setError(message)
      setLiveMessage(`Cycle ${scenario} failed. ${message}`)
    } finally {
      setBusy(false)
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault()
    void execute('ok')
  }

  return (
    <div className="container-wide space-y-4 py-6" aria-busy={busy}>
      <section className="space-y-4">
        <div className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="eyebrow">§ IaaS DBaaS Guard</p>
            <h1 className="mt-1 max-w-4xl text-3xl md:text-4xl">QA harness for a VM that depends on DBaaS</h1>
            <p className="mt-3 max-w-3xl text-sm leading-6 text-fg-secondary">
              Server Pre-QA runs build verification tests (BVT) before Server QA, catching broken images, time
              synchronization problems, and unavailable databases at intake. Tempest checks the OpenStack / IaaS control
              plane, and goss checks the guest VM and its DBaaS dependency. See the{' '}
              <Link href="/quality" className="link">
                Quality
              </Link>{' '}
              page for suites, pass criteria, and referenced quality rules.
            </p>
            <p className="mt-2 max-w-3xl text-sm leading-6 text-fg-secondary">
              The public UI and Worker are mock-only. They do not run real Tempest or open SSH. Mock results are labeled
              mock-simulated. Docker live and GCP live run real goss from the CLI.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <span className="badge-neutral">mock Bench</span>
            <span className="badge-neutral">Tempest lane</span>
            <span className="badge-neutral">goss lane</span>
          </div>
        </div>

        <div className="grid gap-3 md:grid-cols-2">
          <article className="panel p-4" aria-labelledby="tempest-intent-heading">
            <h2 id="tempest-intent-heading" className="text-lg">
              Tempest lane
            </h2>
            <p className="mt-2 text-sm leading-6 text-fg-secondary">
              OpenStack integration checks for the IaaS API and control plane. A named failure here stops the cycle before
              guest validation. Example: <span className="font-mono text-[13px]">identity.issue_token</span>.
            </p>
          </article>
          <article className="panel p-4" aria-labelledby="goss-intent-heading">
            <h2 id="goss-intent-heading" className="text-lg">
              goss lane
            </h2>
            <p className="mt-2 text-sm leading-6 text-fg-secondary">
              Guest validation after the DBaaS dependency exists. Checks the database and SSH access; the GCP live suite
              also checks image consistency and NTP synchronization. Example:{' '}
              <span className="font-mono text-[13px]">pg_isready</span> or{' '}
              <span className="font-mono text-[13px]">ntp-synchronized</span>.
            </p>
          </article>
        </div>
      </section>

      <p className="sr-only" aria-live="polite">
        {liveMessage}
      </p>
      {error && (
        <p className="text-sm text-danger" role="alert">
          {error}
        </p>
      )}

      <LifecycleRail result={visibleResult} busy={busy} />

      {!visibleResult && !busy && (
        <p className="text-sm text-fg-secondary">
          The rail is idle until you run a cycle. Run the ok cycle to fill pass or fail evidence on each step.
        </p>
      )}

      <form onSubmit={onSubmit} className="panel">
        <div className="panel-header">
          <h2 className="text-lg">Run a mock ok cycle</h2>
          <span className="font-mono text-[11px] text-fg-muted">POST /api/runs · scenario ok</span>
        </div>
        <p className="border-b border-line px-4 py-3 text-sm text-fg-secondary">
          Engine, region, and flavor select the mock DBaaS shape for this harness run. Failure modes such as
          provision-fail and goss-fail live on the{' '}
          <Link href="/scenarios" className="link">
            Scenarios
          </Link>{' '}
          page.
        </p>
        <div className="grid gap-3 p-4 md:grid-cols-4">
          <div>
            <label htmlFor="engine" className="field-label">
              Engine
            </label>
            <select id="engine" className="field" value={engine} onChange={(e) => setEngine(e.target.value)}>
              {ENGINES.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="region" className="field-label">
              Region
            </label>
            <select id="region" className="field" value={region} onChange={(e) => setRegion(e.target.value)}>
              {REGIONS.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="flavor" className="field-label">
              Flavor
            </label>
            <select id="flavor" className="field" value={flavor} onChange={(e) => setFlavor(e.target.value)}>
              {FLAVORS.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </div>
          <div className="flex items-end">
            <button className="btn-primary w-full" type="submit" disabled={busy} aria-label="Run ok cycle">
              {busy && activeScenario === 'ok' ? 'Running ok cycle…' : 'Run ok cycle'}
            </button>
          </div>
        </div>
      </form>

      {visibleResult && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <span className={visibleResult.ok ? 'badge-success' : 'badge-danger'}>{visibleResult.ok ? 'pass' : 'fail'}</span>
            <span className="font-mono text-[12px] text-fg-muted">runId {visibleResult.runId ?? 'n/a'}</span>
            <span className="font-mono text-[12px] text-fg-muted">scenario {visibleResult.scenario ?? activeScenario}</span>
            <span className="badge-neutral">Tempest {visibleResult.lanes?.tempest?.status ?? 'n/a'}</span>
            <span className="badge-neutral">goss {visibleResult.lanes?.goss?.status ?? 'n/a'}</span>
            <span className="badge-neutral">
              cleanup {visibleResult.cleaned_up ? 'ok' : visibleResult.cleaned_up === false ? 'failed' : 'n/a'}
            </span>
          </div>
          {visibleResult.error && (
            <p className="text-sm text-danger" role="alert">
              {visibleResult.error}
            </p>
          )}
          <LaneBoard result={visibleResult} />
          <TempestResult result={visibleResult} />
          <TopologyPanel result={visibleResult} />
          <GossResult result={visibleResult} />
        </>
      )}

      <nav className="panel" aria-label="On this site">
        <div className="panel-header">
          <h2 className="text-lg">Where to look next</h2>
        </div>
        <ul className="divide-y divide-line">
          {SITE_MAP.map((item) => (
            <li key={item.href} className="flex flex-col gap-1 px-4 py-3 sm:flex-row sm:items-baseline sm:gap-4">
              {item.href === '/' ? (
                <span className="min-w-28 font-medium text-fg">{item.label}</span>
              ) : (
                <Link href={item.href} className="link min-w-28 font-medium">
                  {item.label}
                </Link>
              )}
              <span className="text-sm text-fg-secondary">
                {item.href === '/' ? `${item.job} You are here.` : item.job}
              </span>
            </li>
          ))}
        </ul>
      </nav>

      <LiveGossSamplePointer />

      <RunHistory
        entries={history}
        onSelect={(entry) => {
          setResult(entry.payload)
          setLiveMessage(`Showing stored run ${entry.runId}`)
          if (!entry.runId || entry.runId.startsWith('local-')) return
          void fetchRun(entry.runId)
            .then((payload) => {
              setResult(payload)
              setLiveMessage(`Reopened run ${entry.runId}`)
            })
            .catch(() => {
              setLiveMessage(`Showing local run ${entry.runId}`)
            })
        }}
      />
    </div>
  )
}
