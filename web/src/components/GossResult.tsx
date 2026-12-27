import type { GossCheck, RunPayload } from '@/lib/api'
import { specForEngine } from '@/lib/scenarios'
import { statusClass, statusLabel } from '@/lib/status'

function fallbackChecks(engine: string): GossCheck[] {
  const postgres = engine.startsWith('postgres') || engine === '5633' || engine === '5715'
  return [
    {
      id: postgres ? 'postgres-ready' : 'mysql-ping',
      title: postgres ? 'pg_isready' : 'mysqladmin ping',
      kind: 'dependency',
      status: 'skip',
    },
    { id: postgres ? 'postgres-select' : 'mysql-select', title: 'SELECT 1', kind: 'dependency', status: 'skip' },
    { id: 'tcp:2222', title: 'tcp:2222', kind: 'harness', status: 'skip' },
    { id: 'sshd', title: 'sshd', kind: 'harness', status: 'skip' },
  ]
}

function kindOf(check: GossCheck): 'dependency' | 'harness' {
  if (check.kind === 'harness' || check.id === 'tcp:2222' || check.id === 'sshd') return 'harness'
  return 'dependency'
}

function CheckTable({
  title,
  caption,
  checks,
  skipped,
}: {
  title: string
  caption: string
  checks: GossCheck[]
  skipped: boolean
}) {
  if (!checks.length) return null
  return (
    <div className="space-y-2">
      <h3 className="text-base">{title}</h3>
      <div className="overflow-x-auto">
        <table className="data-table">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr>
              <th scope="col">check</th>
              <th scope="col">id</th>
              <th scope="col">expected</th>
              <th scope="col">actual</th>
              <th scope="col">status</th>
            </tr>
          </thead>
          <tbody>
            {checks.map((item, index) => (
              <tr key={`${item.id}-${index}`}>
                <th scope="row" className="font-medium">
                  {item.title || item.id}
                </th>
                <td className="font-mono text-[13px]">{item.id}</td>
                <td className="font-mono text-[13px]">{item.expected || '—'}</td>
                <td className="font-mono text-[13px]">{item.actual || (skipped ? 'not run' : '—')}</td>
                <td>
                  <span className={skipped ? 'badge-warning' : statusClass(item.status)}>
                    {skipped ? 'skip' : statusLabel(item.status)}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export default function GossResult({ result }: { result: RunPayload }) {
  const spec = result.goss_spec || specForEngine(result.engine || 'postgres-public')
  const checks = result.goss_checks?.length ? result.goss_checks : fallbackChecks(result.engine || 'postgres-public')
  const skipped = !result.goss_checks?.length
  const failed = (result.goss_checks ?? []).filter((item) => item.status === 'fail')
  const dependency = checks.filter((item) => kindOf(item) === 'dependency')
  const harness = checks.filter((item) => kindOf(item) === 'harness')

  return (
    <section className="panel overflow-hidden" aria-labelledby="goss-heading">
      <div className="panel-header">
        <h2 id="goss-heading" className="text-lg">
          goss checks
        </h2>
        <span className="font-mono text-[13px]">{spec}</span>
      </div>
      <div className="space-y-4 p-4">
        <p className="text-sm text-fg-secondary">
          Spec <span className="font-mono text-[13px]">{spec}</span>
          {' · '}
          mode <span className="font-mono text-[13px]">{result.goss_mode || 'mock-simulated'}</span>
          {' · '}
          Failed: <span className="num">{result.goss_failed ?? (skipped ? 'skipped' : failed.length)}</span>
        </p>
        <p className="text-sm text-fg-secondary">
          {result.goss_note ||
            'This web run is mock. Real goss over SSH is CLI Docker or CLI GCP live. Mock check results are evaluated from the engine spec against DBaaS and VM state.'}
        </p>
        {failed.length > 0 && (
          <p className="text-sm text-danger" role="alert">
            Failed check{failed.length === 1 ? '' : 's'}: {failed.map((item) => item.title || item.id).join(', ')}
          </p>
        )}
        <CheckTable
          title="DB dependency checks"
          caption={`Database dependency checks from ${spec}`}
          checks={dependency}
          skipped={skipped}
        />
        <CheckTable
          title="Harness checks"
          caption={`Harness checks tcp:2222 and sshd from ${spec}`}
          checks={harness}
          skipped={skipped}
        />
        {result.goss_output && <pre className="code-block">{result.goss_output}</pre>}
      </div>
    </section>
  )
}
