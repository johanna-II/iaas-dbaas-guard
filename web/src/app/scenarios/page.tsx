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
      <p className="eyebrow">Scenarios</p>
      <h1 className="text-3xl">Mock failure modes</h1>
      <div className="panel overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-line text-left font-mono text-[11px] uppercase text-fg-muted">
              <th className="px-3 py-2">id</th>
              <th className="px-3 py-2">expected</th>
            </tr>
          </thead>
          <tbody>
            {SCENARIOS.map(([id, expected]) => (
              <tr key={id} className="border-b border-line last:border-0">
                <td className="px-3 py-2 font-mono">{id}</td>
                <td className="px-3 py-2">{expected}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
