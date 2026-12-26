import type { RunPayload } from '@/lib/api'

function value(text: string | number | null | undefined, fallback = 'none'): string {
  if (text === null || text === undefined || text === '') return fallback
  return String(text)
}

export default function TopologyPanel({ result }: { result: RunPayload }) {
  const rows = [
    ['dbaas id', value(result.dbaas_id)],
    ['engine', `${value(result.engine)} · ${value(result.family, 'family n/a')}`],
    ['network / port', `${value(result.network_type, 'n/a')} · ${value(result.engine_port, 'n/a')}`],
    ['VM', value(result.vm_id)],
    ['match', value(result.match_reason, 'n/a')],
    ['Tempest lane', `${value(result.lanes?.tempest?.status, 'n/a')} · ${value(result.tempest_mode, 'n/a')}`],
    ['goss lane', `${value(result.lanes?.goss?.status, 'n/a')} · ${value(result.goss_mode, 'n/a')}`],
    ['cleanup', result.cleaned_up ? 'ok' : result.cleaned_up === false ? 'failed' : 'n/a'],
    ['status', value(result.dbaas_status, 'n/a')],
    ['public ip', value(result.public_ip)],
    ['private ip', value(result.private_ip)],
  ]

  return (
    <section className="panel overflow-hidden" aria-labelledby="topology-heading">
      <div className="panel-header">
        <h2 id="topology-heading" className="text-lg">
          Topology
        </h2>
        <span className="badge-neutral">mock inventory</span>
      </div>
      <div className="overflow-x-auto">
      <table className="data-table">
        <caption className="sr-only">DBaaS, engine, VM, and cleanup for this cycle</caption>
        <tbody>
          {rows.map(([label, cell]) => (
            <tr key={label}>
              <th scope="row">{label}</th>
              <td className="font-mono text-[13px]">{cell}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </section>
  )
}
