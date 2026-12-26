import type { LaneResult, RunPayload } from '@/lib/api'
import { statusClass, statusLabel } from '@/lib/status'

function laneOf(
  result: RunPayload,
  key: 'tempest' | 'goss',
): { status: string; mode: string; failed: string; simulated: boolean } {
  const lane: LaneResult | undefined = result.lanes?.[key]
  if (lane?.status) {
    return {
      status: lane.status,
      mode: lane.mode || (key === 'tempest' ? result.tempest_mode : result.goss_mode) || 'mock-simulated',
      failed: lane.failed === null || lane.failed === undefined ? 'n/a' : String(lane.failed),
      simulated: Boolean(lane.simulated ?? (key === 'tempest' ? result.tempest_simulated : result.goss_simulated)),
    }
  }
  if (key === 'tempest') {
    const failed = result.tempest_failed
    const status = failed ? 'fail' : result.tempest_checks?.length ? 'pass' : 'skip'
    return {
      status,
      mode: result.tempest_mode || 'mock-simulated',
      failed: failed === null || failed === undefined ? 'n/a' : String(failed),
      simulated: Boolean(result.tempest_simulated),
    }
  }
  const failed = result.goss_failed
  const status = failed ? 'fail' : result.goss_checks?.length ? 'pass' : 'skip'
  return {
    status,
    mode: result.goss_mode || 'mock-simulated',
    failed: failed === null || failed === undefined ? 'n/a' : String(failed),
    simulated: Boolean(result.goss_simulated),
  }
}

export default function LaneBoard({ result }: { result: RunPayload }) {
  const tempest = laneOf(result, 'tempest')
  const goss = laneOf(result, 'goss')

  return (
    <section className="panel" aria-labelledby="lanes-heading">
      <div className="panel-header">
        <h2 id="lanes-heading" className="text-lg">
          QA lanes
        </h2>
        <span className="font-mono text-[11px] text-fg-muted">Tempest API → goss guest → cleanup</span>
      </div>
      <div className="grid gap-px bg-line md:grid-cols-2">
        <article className="bg-raised p-4" aria-labelledby="tempest-lane-heading">
          <h3 id="tempest-lane-heading" className="text-base">
            Tempest lane
          </h3>
          <p className="mt-2 text-sm text-fg-secondary">OpenStack / IaaS API and control-plane checks.</p>
          <p className="mt-3">
            <span className={statusClass(tempest.status)}>{statusLabel(tempest.status)}</span>
          </p>
          <dl className="mt-3 space-y-1 text-sm">
            <div>
              <dt className="text-fg-muted">mode</dt>
              <dd className="font-mono text-[13px]">{tempest.mode}</dd>
            </div>
            <div>
              <dt className="text-fg-muted">failed checks</dt>
              <dd className="font-mono text-[13px]">{tempest.failed}</dd>
            </div>
            <div>
              <dt className="text-fg-muted">honesty</dt>
              <dd>{tempest.simulated ? 'mock-simulated, not a real Tempest cloud run' : tempest.mode}</dd>
            </div>
          </dl>
        </article>
        <article className="bg-raised p-4" aria-labelledby="goss-lane-heading">
          <h3 id="goss-lane-heading" className="text-base">
            goss lane
          </h3>
          <p className="mt-2 text-sm text-fg-secondary">Guest / VM validation after the instance and DBaaS dependency exist.</p>
          <p className="mt-3">
            <span className={statusClass(goss.status)}>{statusLabel(goss.status)}</span>
          </p>
          <dl className="mt-3 space-y-1 text-sm">
            <div>
              <dt className="text-fg-muted">mode</dt>
              <dd className="font-mono text-[13px]">{goss.mode}</dd>
            </div>
            <div>
              <dt className="text-fg-muted">failed checks</dt>
              <dd className="font-mono text-[13px]">{goss.failed}</dd>
            </div>
            <div>
              <dt className="text-fg-muted">honesty</dt>
              <dd>{goss.simulated ? 'mock-simulated, not real goss over SSH' : goss.mode}</dd>
            </div>
          </dl>
        </article>
      </div>
    </section>
  )
}
