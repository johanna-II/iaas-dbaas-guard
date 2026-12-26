'use client'

import { FormEvent, useMemo, useState } from 'react'
import { runScenario, type RunPayload } from '@/lib/api'

const ENGINES = ['postgres-public', 'postgres-private', 'mysql-public', 'mysql-private', 'mysql-ha']
const REGIONS = ['kr', 'jp', 'us', 'eu']
const SCENARIOS = ['ok', 'provision-fail', 'connect-fail', 'slow', 'quota', 'iaas-missing', 'goss-fail']

export default function HomePage() {
  const [engine, setEngine] = useState('postgres-public')
  const [region, setRegion] = useState('kr')
  const [scenario, setScenario] = useState('ok')
  const [flavor, setFlavor] = useState('db.small')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<RunPayload | null>(null)
  const [error, setError] = useState<string | null>(null)

  const summary = useMemo(() => {
    if (!result) return 'idle'
    return result.ok ? 'pass' : 'fail'
  }, [result])

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const { payload } = await runScenario({ engine, region, scenario, flavor })
      setResult(payload)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'request failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="container-wide space-y-4 py-6">
      <section>
        <p className="eyebrow">Playground</p>
        <h1 className="mt-1 text-3xl">IaaS + DBaaS mock bench</h1>
        <p className="mt-2 max-w-2xl text-sm text-fg-secondary">
          Create a mock DBaaS instance, wait for STABLE, find the VM, and validate the dependency with the goss
          tool. Live Docker runs stay on the CLI.
        </p>
      </section>

      <div className="grid gap-4 lg:grid-cols-12">
        <form onSubmit={onSubmit} className="panel space-y-3 p-4 lg:col-span-5">
          <label className="block text-xs text-fg-secondary">
            Engine
            <select className="field mt-1" value={engine} onChange={(e) => setEngine(e.target.value)}>
              {ENGINES.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <label className="block text-xs text-fg-secondary">
            Region
            <select className="field mt-1" value={region} onChange={(e) => setRegion(e.target.value)}>
              {REGIONS.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <label className="block text-xs text-fg-secondary">
            Flavor
            <select className="field mt-1" value={flavor} onChange={(e) => setFlavor(e.target.value)}>
              <option>db.small</option>
              <option>db.medium</option>
            </select>
          </label>
          <label className="block text-xs text-fg-secondary">
            Scenario
            <select className="field mt-1" value={scenario} onChange={(e) => setScenario(e.target.value)}>
              {SCENARIOS.map((item) => (
                <option key={item}>{item}</option>
              ))}
            </select>
          </label>
          <button className="btn-primary" type="submit" disabled={busy}>
            {busy ? 'Running…' : 'Run mock cycle'}
          </button>
        </form>

        <section className="panel p-4 lg:col-span-7">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-xl">Result</h2>
            <span className={summary === 'pass' ? 'badge-success' : summary === 'fail' ? 'badge-danger' : 'badge-neutral'}>
              {summary}
            </span>
          </div>
          {error && <p className="text-sm text-danger">{error}</p>}
          {!result && !error && <p className="text-sm text-fg-muted">Run a scenario to inspect the lifecycle.</p>}
          {result && (
            <div className="space-y-3">
              <p className="text-sm">
                status {result.dbaas_status ?? 'n/a'} · vm {result.vm_id ?? 'none'} · goss Failed:{' '}
                {result.goss_failed ?? 'n/a'}
              </p>
              {result.error && <p className="text-sm text-danger">{result.error}</p>}
              <ol className="space-y-1 text-sm">
                {(result.steps ?? []).map((step) => (
                  <li key={`${step.name}-${step.detail}`}>
                    <span className="font-mono text-xs">{step.status}</span> {step.name}{' '}
                    <span className="text-fg-muted">{step.detail}</span>
                  </li>
                ))}
              </ol>
              {result.goss_output && <pre className="code-block">{result.goss_output}</pre>}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
