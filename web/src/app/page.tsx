'use client'

import { FormEvent, useState, useSyncExternalStore } from 'react'
import GossResult from '@/components/GossResult'
import LaneBoard from '@/components/LaneBoard'
import LifecycleRail from '@/components/LifecycleRail'
import RunHistory from '@/components/RunHistory'
import TempestResult from '@/components/TempestResult'
import TopologyPanel from '@/components/TopologyPanel'
import { fetchRun, runScenario, type RunPayload } from '@/lib/api'
import { getServerHistory, readHistory, rememberRun, subscribeHistory } from '@/lib/history'
import { ENGINES, expectedStopLabel, FLAVORS, REGIONS, SCENARIOS, type ScenarioId } from '@/lib/scenarios'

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
      <section className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="eyebrow">§ QA platform</p>
          <h1 className="mt-1 text-3xl md:text-4xl">IaaS + DBaaS QA platform</h1>
          <p className="mt-2 max-w-3xl text-sm text-fg-secondary">
            One run story: Tempest API and control-plane checks, then DBaaS lifecycle, then goss guest checks, then
            cleanup. The Worker does not run real Tempest or open SSH. Mock results are labeled mock-simulated.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <span className="badge-neutral">mock</span>
          <span className="badge-neutral">Tempest lane</span>
          <span className="badge-neutral">goss lane</span>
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

      <form onSubmit={onSubmit} className="panel">
        <div className="panel-header">
          <h2 className="text-lg">Cycle parameters</h2>
          <span className="font-mono text-[11px] text-fg-muted">POST /api/runs</span>
        </div>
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

      <section className="panel overflow-hidden" aria-labelledby="modes-heading">
        <div className="panel-header">
          <h2 id="modes-heading" className="text-lg">
            Scenario choices
          </h2>
          <span className="badge-neutral">{SCENARIOS.length} runnable</span>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table">
            <caption className="sr-only">Runnable mock scenarios with the expected stop and end state</caption>
            <thead>
              <tr>
                <th scope="col">scenario</th>
                <th scope="col">expected stop</th>
                <th scope="col">expected end state</th>
                <th scope="col">action</th>
              </tr>
            </thead>
            <tbody>
              {SCENARIOS.map((item) => (
                <tr key={item.id}>
                  <th scope="row" className="font-mono text-[13px] font-medium">
                    {item.id}
                  </th>
                  <td>{expectedStopLabel(item)}</td>
                  <td>{item.expectedEnd}</td>
                  <td>
                    <button
                      type="button"
                      className="btn-secondary btn-sm"
                      disabled={busy}
                      onClick={() => void execute(item.id)}
                      aria-label={`Run ${item.id} scenario`}
                    >
                      {busy && activeScenario === item.id ? 'Running…' : `Run ${item.id}`}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <LifecycleRail result={visibleResult} busy={busy} />

      {visibleResult && (
        <>
          <div className="flex flex-wrap items-center gap-2">
            <span className={visibleResult.ok ? 'badge-success' : 'badge-danger'}>{visibleResult.ok ? 'pass' : 'fail'}</span>
            <span className="font-mono text-[12px] text-fg-muted">runId {visibleResult.runId ?? 'n/a'}</span>
            <span className="font-mono text-[12px] text-fg-muted">scenario {visibleResult.scenario ?? activeScenario}</span>
            <span className="badge-neutral">Tempest {visibleResult.lanes?.tempest?.status ?? 'n/a'}</span>
            <span className="badge-neutral">goss {visibleResult.lanes?.goss?.status ?? 'n/a'}</span>
            <span className="badge-neutral">cleanup {visibleResult.cleaned_up ? 'ok' : visibleResult.cleaned_up === false ? 'failed' : 'n/a'}</span>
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
