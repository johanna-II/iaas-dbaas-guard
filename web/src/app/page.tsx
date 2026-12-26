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
      <section className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="eyebrow">§ Playground</p>
          <h1 className="mt-1 text-3xl md:text-4xl">IaaS + DBaaS mock bench</h1>
          <p className="mt-2 max-w-2xl text-sm text-fg-secondary">
            Create a mock DBaaS instance, wait for STABLE, find the VM, and validate the dependency with the goss
            tool. Live Docker runs stay on the CLI.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <span className="badge-neutral">mock</span>
          <span className="badge-neutral">7 scenarios</span>
          <span className="badge-neutral">goss</span>
        </div>
      </section>

      <div className="grid gap-4 lg:grid-cols-12">
        <form onSubmit={onSubmit} className="panel lg:col-span-5">
          <div className="panel-header">
            <h2 className="text-lg">Run parameters</h2>
            <span className="font-mono text-[11px] text-fg-muted">POST /api/runs</span>
          </div>
          <div className="space-y-3 p-4">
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
                <option>db.small</option>
                <option>db.medium</option>
              </select>
            </div>
            <div>
              <label htmlFor="scenario" className="field-label">
                Scenario
              </label>
              <select id="scenario" className="field field-mono" value={scenario} onChange={(e) => setScenario(e.target.value)}>
                {SCENARIOS.map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </div>
            <button className="btn-primary" type="submit" disabled={busy}>
              {busy ? 'Running…' : 'Run mock cycle'}
            </button>
          </div>
        </form>

        <section className="panel lg:col-span-7" aria-labelledby="result-heading">
          <div className="panel-header">
            <h2 id="result-heading" className="text-lg">
              Result
            </h2>
            <span className={summary === 'pass' ? 'badge-success' : summary === 'fail' ? 'badge-danger' : 'badge-neutral'}>
              {summary}
            </span>
          </div>
          {error && (
            <p className="px-4 py-3 text-sm text-danger" role="alert">
              {error}
            </p>
          )}
          {!result && !error && (
            <div className="px-6 py-14 text-center">
              <p className="font-serif text-xl text-fg">No result yet.</p>
              <p className="mx-auto mt-2 max-w-sm text-sm text-fg-secondary">
                Choose an engine, region, and scenario, then run the mock cycle.
              </p>
            </div>
          )}
          {result && (
            <div className="space-y-3 p-4">
              <p className="text-sm">
                status <span className="font-mono text-[13px]">{result.dbaas_status ?? 'n/a'}</span>
                {' · '}
                vm <span className="font-mono text-[13px]">{result.vm_id ?? 'none'}</span>
                {' · '}
                goss Failed: <span className="num">{result.goss_failed ?? 'n/a'}</span>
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
