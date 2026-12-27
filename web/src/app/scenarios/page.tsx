'use client'

import { useState } from 'react'
import GossResult from '@/components/GossResult'
import LaneBoard from '@/components/LaneBoard'
import LifecycleRail from '@/components/LifecycleRail'
import TempestResult from '@/components/TempestResult'
import TopologyPanel from '@/components/TopologyPanel'
import { runScenario, type RunPayload } from '@/lib/api'
import { rememberRun } from '@/lib/history'
import { expectedStopLabel, SCENARIOS, type ScenarioId } from '@/lib/scenarios'
import { statusClass } from '@/lib/status'

type RowResult = {
  payload?: RunPayload
  error?: string
}

export default function ScenariosPage() {
  const [busyId, setBusyId] = useState<string | null>(null)
  const [results, setResults] = useState<Record<string, RowResult>>({})
  const [selected, setSelected] = useState<RunPayload | null>(null)
  const [liveMessage, setLiveMessage] = useState('Scenarios are idle.')
  const busy = busyId !== null

  async function runOne(id: ScenarioId) {
    setBusyId(id)
    setLiveMessage(`Running ${id} scenario`)
    try {
      const { payload } = await runScenario({
        engine: 'postgres-public',
        region: 'kr',
        scenario: id,
        flavor: 'db.small',
      })
      rememberRun(payload)
      setResults((current) => ({ ...current, [id]: { payload } }))
      setSelected(payload)
      setLiveMessage(payload.ok ? `${id} passed` : `${id} failed: ${payload.error || 'see evidence'}`)
      return payload
    } catch (err) {
      const message = err instanceof Error ? err.message : 'request failed'
      setResults((current) => ({ ...current, [id]: { error: message } }))
      setLiveMessage(`${id} failed: ${message}`)
      return null
    } finally {
      setBusyId(null)
    }
  }

  async function runAll() {
    setLiveMessage('Running all eight scenarios')
    for (const item of SCENARIOS) {
      setBusyId(item.id)
      try {
        const { payload } = await runScenario({
          engine: 'postgres-public',
          region: 'kr',
          scenario: item.id,
          flavor: 'db.small',
        })
        rememberRun(payload)
        setResults((current) => ({ ...current, [item.id]: { payload } }))
        setSelected(payload)
      } catch (err) {
        const message = err instanceof Error ? err.message : 'request failed'
        setResults((current) => ({ ...current, [item.id]: { error: message } }))
      }
    }
    setBusyId(null)
    setLiveMessage('Finished running all eight scenarios')
  }

  return (
    <div className="container-wide space-y-4 py-6" aria-busy={busy}>
      <section className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="eyebrow">§ Scenarios</p>
          <h1 className="mt-1 text-3xl md:text-4xl">Runnable failure modes</h1>
          <p className="mt-2 max-w-2xl text-sm text-fg-secondary">
            Each scenario posts to the mock API with postgres-public. One run shows the Tempest lane, then the goss lane,
            then cleanup. Bench runs the ok cycle with a chosen engine. The Worker does not execute real Tempest or open
            SSH.
          </p>
        </div>
        <button
          type="button"
          className="btn-primary"
          disabled={busy}
          onClick={() => void runAll()}
          aria-label="Run all eight scenarios"
        >
          {busyId ? 'Running…' : 'Run all'}
        </button>
      </section>

      <p className="sr-only" aria-live="polite">
        {liveMessage}
      </p>

      <div className="panel overflow-hidden">
        <div className="panel-header">
          <h2 className="text-lg">Catalog</h2>
          <span className="badge-neutral">{SCENARIOS.length} ids</span>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table">
            <caption className="sr-only">Mock scenarios with expected stop, expected end state, and last run result</caption>
            <thead>
              <tr>
                <th scope="col" className="whitespace-nowrap">
                  id
                </th>
                <th scope="col" className="whitespace-nowrap">
                  expected stop
                </th>
                <th scope="col">expected end state</th>
                <th scope="col" className="whitespace-nowrap">
                  Tempest
                </th>
                <th scope="col" className="whitespace-nowrap">
                  goss
                </th>
                <th scope="col" className="whitespace-nowrap">
                  last result
                </th>
                <th scope="col" className="whitespace-nowrap">
                  action
                </th>
              </tr>
            </thead>
            <tbody>
              {SCENARIOS.map((item) => {
                const row = results[item.id]
                const label = row?.error ? 'fail' : row?.payload ? (row.payload.ok ? 'pass' : 'fail') : 'idle'
                const tempest = row?.payload?.lanes?.tempest?.status || (row ? 'n/a' : 'idle')
                const goss = row?.payload?.lanes?.goss?.status || (row ? 'n/a' : 'idle')
                return (
                  <tr key={item.id}>
                    <th scope="row" className="whitespace-nowrap align-middle font-mono text-[13px] font-medium">
                      {item.id}
                    </th>
                    <td className="whitespace-nowrap align-middle">{expectedStopLabel(item)}</td>
                    <td className="align-middle">{item.expectedEnd}</td>
                    <td className="align-middle">
                      <span className={tempest === 'idle' ? 'badge-neutral' : statusClass(tempest)}>{tempest}</span>
                    </td>
                    <td className="align-middle">
                      <span className={goss === 'idle' ? 'badge-neutral' : statusClass(goss)}>{goss}</span>
                    </td>
                    <td className="align-middle">
                      <span className={label === 'idle' ? 'badge-neutral' : statusClass(label)}>{label}</span>
                    </td>
                    <td className="whitespace-nowrap align-middle">
                      <button
                        type="button"
                        className="btn-secondary btn-sm whitespace-nowrap"
                        disabled={busy}
                        onClick={() => void runOne(item.id)}
                        aria-label={`Run ${item.id} scenario`}
                      >
                        {busyId === item.id ? 'Running…' : `Run ${item.id}`}
                      </button>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>

      {selected && (
        <>
          {selected.error && (
            <p className="text-sm text-danger" role="alert">
              {selected.error}
            </p>
          )}
          <LifecycleRail result={selected} busy={busy} />
          <LaneBoard result={selected} />
          <TempestResult result={selected} />
          <TopologyPanel result={selected} />
          <GossResult result={selected} />
        </>
      )}
    </div>
  )
}
