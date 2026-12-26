const SCENARIOS = [
  ['ok', 'DBaaS STABLE, VM found, goss Failed: 0'],
  ['provision-fail', 'DBaaS ends in FAIL_TO_CREATE'],
  ['connect-fail', 'DBaaS ends in FAIL_TO_CONNECT'],
  ['slow', 'Extra polls before STABLE'],
  ['quota', 'Create rejected with HTTP 429'],
  ['iaas-missing', 'STABLE DBaaS with no matching VM'],
  ['goss-fail', 'goss reports Failed: 1'],
]

export default function ScenariosPage() {
  return (
    <div className="container-wide space-y-4 py-6">
      <section>
        <p className="eyebrow">§ Scenarios</p>
        <h1 className="mt-1 text-3xl md:text-4xl">Mock failure modes</h1>
        <p className="mt-2 max-w-2xl text-sm text-fg-secondary">
          Each id is sent as <span className="font-mono text-[13px]">X-Mock-Scenario</span> when the playground runs a cycle.
        </p>
      </section>
      <div className="panel overflow-hidden">
        <div className="panel-header">
          <h2 className="text-lg">Catalog</h2>
          <span className="badge-neutral">{SCENARIOS.length} ids</span>
        </div>
        <table className="data-table">
          <thead>
            <tr>
              <th>id</th>
              <th>expected</th>
            </tr>
          </thead>
          <tbody>
            {SCENARIOS.map(([id, expected]) => (
              <tr key={id}>
                <td className="font-mono text-[13px]">{id}</td>
                <td>{expected}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
