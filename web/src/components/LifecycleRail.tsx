import type { LifecycleStep, RunPayload } from '@/lib/api'
import { LIFECYCLE_STEPS } from '@/lib/scenarios'
import { statusClass, statusLabel } from '@/lib/status'

function stepFor(result: RunPayload | null, name: string): LifecycleStep | undefined {
  return result?.steps?.find((step) => step.name === name)
}

export default function LifecycleRail({
  result,
  busy,
}: {
  result: RunPayload | null
  busy: boolean
}) {
  return (
    <section className="panel" aria-labelledby="rail-heading" aria-busy={busy}>
      <div className="panel-header flex-wrap">
        <h2 id="rail-heading" className="text-lg">
          Lifecycle rail
        </h2>
        <span className="max-w-full font-mono text-[11px] text-fg-muted">
          tempest-api → create-dbaas → wait-stable → find-vm → goss-validate → cleanup
        </span>
      </div>
      <p className="border-b border-line px-4 py-3 text-sm text-fg-secondary">
        Tempest runs first. The guest is checked only after DBaaS is STABLE and the dependent VM is found. Cleanup always
        runs.
      </p>
      <ol className="grid gap-px bg-line sm:grid-cols-2 xl:grid-cols-6">
        {LIFECYCLE_STEPS.map((item, index) => {
          const step = stepFor(result, item.name)
          const status = busy ? 'running' : step ? statusLabel(step.status) : 'idle'
          return (
            <li key={item.name} className="bg-raised p-4">
              <p className="font-mono text-[11px] text-fg-muted">
                {index + 1} · {item.label}
              </p>
              <p className="mt-2">
                <span className={step && !busy ? statusClass(step.status) : 'badge-neutral'}>{status}</span>
              </p>
              <dl className="mt-3 space-y-1 text-sm">
                <div>
                  <dt className="text-fg-muted">expected</dt>
                  <dd className="font-mono text-[13px] [overflow-wrap:anywhere]">{step?.expected || item.expected}</dd>
                </div>
                <div>
                  <dt className="text-fg-muted">actual</dt>
                  <dd className="font-mono text-[13px] [overflow-wrap:anywhere]">
                    {busy ? 'running' : step?.actual || step?.detail || '—'}
                  </dd>
                </div>
              </dl>
            </li>
          )
        })}
      </ol>
    </section>
  )
}
