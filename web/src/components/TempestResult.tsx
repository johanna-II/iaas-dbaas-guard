import type { RunPayload, TempestCheck } from '@/lib/api'
import { statusClass, statusLabel } from '@/lib/status'

function fallbackChecks(): TempestCheck[] {
  return [
    { id: 'identity.issue_token', title: 'Identity token', expected: 'token issued', status: 'skip' },
    { id: 'compute.servers_list', title: 'Compute servers list', expected: 'servers listed', status: 'skip' },
    { id: 'network.api_available', title: 'Network API', expected: 'network api reachable', status: 'skip' },
    { id: 'dbaas.engine_catalog', title: 'DBaaS engine catalog', expected: 'engines listed', status: 'skip' },
    { id: 'control.health', title: 'Control-plane health', expected: 'health ok', status: 'skip' },
  ]
}

export default function TempestResult({ result }: { result: RunPayload }) {
  const spec = result.tempest_spec || 'specs/tempest/catalog.yaml'
  const checks = result.tempest_checks?.length ? result.tempest_checks : fallbackChecks()
  const skipped = !result.tempest_checks?.length
  const failed = (result.tempest_checks ?? []).filter((item) => item.status === 'fail')
  const mode = result.tempest_mode || 'mock-simulated'

  return (
    <section className="panel overflow-hidden" aria-labelledby="tempest-heading">
      <div className="panel-header">
        <h2 id="tempest-heading" className="text-lg">
          Tempest API checks
        </h2>
        <span className="font-mono text-[13px]">{spec}</span>
      </div>
      <div className="space-y-4 p-4">
        <p className="text-sm text-fg-secondary">
          Spec <span className="font-mono text-[13px]">{spec}</span>
          {' · '}
          mode <span className="font-mono text-[13px]">{mode}</span>
          {' · '}
          Failed: <span className="num">{result.tempest_failed ?? (skipped ? 'skipped' : failed.length)}</span>
        </p>
        <p className="text-sm text-fg-secondary">
          {result.tempest_note ||
            'This web run is mock. The Worker does not execute the Tempest suite and does not talk to an OpenStack cloud. A mock run is not a real Tempest cloud run.'}
        </p>
        {failed.length > 0 && (
          <p className="text-sm text-danger" role="alert">
            Failed Tempest check{failed.length === 1 ? '' : 's'}: {failed.map((item) => item.title || item.id).join(', ')}
          </p>
        )}
        <div className="overflow-x-auto">
          <table className="data-table">
            <caption className="sr-only">Tempest OpenStack and IaaS API checks from {spec}</caption>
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
              {checks.map((item) => (
                <tr key={item.id}>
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
    </section>
  )
}
