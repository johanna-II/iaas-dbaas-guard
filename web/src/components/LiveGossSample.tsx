import Link from 'next/link'
import liveSample from '../../public/live-sample.json'
import { statusClass, statusLabel } from '@/lib/status'

type SampleCheck = (typeof liveSample.goss_checks)[number]

function CheckTable({
  title,
  caption,
  checks,
}: {
  title?: string
  caption: string
  checks: SampleCheck[]
}) {
  return (
    <div className="space-y-2">
      {title ? <h3 className="text-base">{title}</h3> : null}
      <div className="overflow-x-auto">
        <table className="data-table">
          <caption className="sr-only">{caption}</caption>
          <thead>
            <tr>
              <th scope="col">check</th>
              <th scope="col" className="hidden sm:table-cell">id</th>
              <th scope="col" className="hidden sm:table-cell">expected</th>
              <th scope="col" className="hidden sm:table-cell">actual</th>
              <th scope="col">status</th>
            </tr>
          </thead>
          <tbody>
            {checks.map((item, index) => (
              <tr key={`${item.id}-${index}`}>
                <th scope="row" className="font-medium">
                  {item.title}
                  <span className="mt-1 block font-mono text-[12px] font-normal text-fg-secondary [overflow-wrap:anywhere] sm:hidden">
                    {item.id}
                    <br />
                    expected: {item.expected} · actual: {item.actual}
                  </span>
                </th>
                <td className="hidden font-mono text-[13px] sm:table-cell">{item.id}</td>
                <td className="hidden font-mono text-[13px] sm:table-cell">{item.expected}</td>
                <td className="hidden font-mono text-[13px] sm:table-cell">{item.actual}</td>
                <td>
                  <span className={statusClass(item.status)}>{statusLabel(item.status)}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

export function LiveGossSamplePointer() {
  return (
    <section className="panel" aria-labelledby="live-sample-pointer-heading">
      <div className="panel-header">
        <h2 id="live-sample-pointer-heading" className="text-lg">
          Recorded live goss sample
        </h2>
        <span className="badge-neutral">Quality</span>
      </div>
      <div className="space-y-2 p-4">
        <p className="text-sm text-fg-secondary">
          This Bench run is mock-only. The recorded GCP live CLI result covers {liveSample.goss_checks.length} checks,
          including image consistency and NTP synchronization, with VM names masked.
        </p>
        <p>
          <Link href="/quality#live-sample-heading" className="link">
            Open the recorded live sample
          </Link>
        </p>
      </div>
    </section>
  )
}

export default function LiveGossSample() {
  const baseline = liveSample.goss_checks.filter((item) => item.kind === 'baseline')
  const dependency = liveSample.goss_checks.filter((item) => item.kind === 'dependency')
  const harness = liveSample.goss_checks.filter((item) => item.kind === 'harness')

  return (
    <section className="panel overflow-hidden" aria-labelledby="live-sample-heading">
      <div className="panel-header">
        <h2 id="live-sample-heading" className="scroll-mt-24 text-lg">
          Recorded live goss sample
        </h2>
        <span className="badge-success">Failed: 0</span>
      </div>
      <div className="space-y-4 p-4">
        <p className="text-sm text-fg-secondary">
          This is a checked-in CLI result from GCP live, not a run from this page. The public UI stays mock-only and does
          not open SSH. Recorded {liveSample.recordedAt}.
        </p>
        <div className="flex flex-wrap gap-2">
          <span className="badge-success">pass</span>
          <span className="badge-neutral">live</span>
          <span className="badge-warning">Tempest {liveSample.lanes.tempest.status}</span>
          <span className="badge-success">goss {liveSample.lanes.goss.status}</span>
          <span className="badge-success">cleanup ok</span>
        </div>
        <CheckTable
          title="Guest baseline checks"
          caption="Recorded GCP live image and time synchronization checks"
          checks={baseline}
        />
        <details className="border-t border-line pt-3">
          <summary className="cursor-pointer text-sm font-medium text-fg">
            Run details and lifecycle ({liveSample.steps.length} steps)
          </summary>
          <div className="mt-4 space-y-4">
            <dl className="grid gap-3 text-sm md:grid-cols-2">
              <div>
                <dt className="text-fg-muted">source</dt>
                <dd className="font-mono text-[13px]">{liveSample.source}</dd>
              </div>
              <div>
                <dt className="text-fg-muted">VM</dt>
                <dd className="font-mono text-[13px]">{liveSample.vm_id} · masked</dd>
              </div>
              <div>
                <dt className="text-fg-muted">stand-in DB</dt>
                <dd className="font-mono text-[13px]">
                  {liveSample.dbaas_name} · {liveSample.private_ip} · {liveSample.dbaas_status}
                </dd>
              </div>
              <div>
                <dt className="text-fg-muted">goss spec</dt>
                <dd className="font-mono text-[13px]">{liveSample.goss_spec}</dd>
              </div>
            </dl>
            <ol className="grid gap-px bg-line sm:grid-cols-2 xl:grid-cols-4">
              {liveSample.steps.map((step, index) => (
                <li key={step.name} className="bg-raised p-3">
                  <p className="font-mono text-[11px] text-fg-muted">
                    {index + 1} · {step.name}
                  </p>
                  <p className="mt-2">
                    <span className={statusClass(step.status)}>{statusLabel(step.status)}</span>
                  </p>
                  <p className="mt-2 font-mono text-[12px] text-fg-secondary">{step.detail}</p>
                </li>
              ))}
            </ol>
          </div>
        </details>
        <details className="border-t border-line pt-3">
          <summary className="cursor-pointer text-sm font-medium text-fg">
            DB dependency checks ({dependency.length})
          </summary>
          <div className="mt-4">
            <CheckTable
              caption="Recorded GCP live database dependency checks"
              checks={dependency}
            />
          </div>
        </details>
        <details className="border-t border-line pt-3">
          <summary className="cursor-pointer text-sm font-medium text-fg">
            Harness checks ({harness.length})
          </summary>
          <div className="mt-4">
            <CheckTable
              caption="Recorded GCP live guest and harness checks"
              checks={harness}
            />
          </div>
        </details>
        <details className="border-t border-line pt-3">
          <summary className="cursor-pointer text-sm font-medium text-fg">Raw goss output</summary>
          <pre className="code-block mt-4">{liveSample.goss_output}</pre>
        </details>
        <p className="text-sm text-fg-secondary">{liveSample.note}</p>
      </div>
    </section>
  )
}
