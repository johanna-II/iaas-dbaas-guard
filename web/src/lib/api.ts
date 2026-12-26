export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, '') || 'https://guard-api.janetheglory.workers.dev'

export type StepStatus = 'pass' | 'fail' | 'skip' | 'ok' | string

export type LifecycleStep = {
  name: string
  status: StepStatus
  detail?: string
  expected?: string
  actual?: string
  elapsed_ms?: number
}

export type GossCheck = {
  id: string
  title?: string
  spec?: string
  expected?: string
  actual?: string
  status: string
  kind?: string
  resource?: string
}

export type TempestCheck = {
  id: string
  title?: string
  spec?: string
  expected?: string
  actual?: string
  status: string
  service?: string
  method?: string
  path?: string
}

export type LaneResult = {
  status?: string
  mode?: string
  failed?: number | null
  simulated?: boolean
  note?: string
}

export type RunPayload = {
  runId?: string
  ok: boolean
  mode?: string
  scenario?: string
  engine?: string
  engine_alias?: string
  family?: string | null
  engine_port?: number | null
  region?: string
  flavor?: string
  network_type?: string
  error?: string | null
  goss_failed?: number | null
  goss_output?: string
  goss_spec?: string | null
  goss_mode?: string | null
  goss_simulated?: boolean
  goss_note?: string
  goss_checks?: GossCheck[]
  dbaas_id?: string | null
  dbaas_name?: string | null
  dbaas_status?: string | null
  vm_id?: string | null
  public_ip?: string | null
  private_ip?: string | null
  match_reason?: string | null
  tempest_failed?: number | null
  tempest_spec?: string | null
  tempest_conf?: string | null
  tempest_mode?: string | null
  tempest_simulated?: boolean
  tempest_note?: string
  tempest_checks?: TempestCheck[]
  lanes?: {
    tempest?: LaneResult
    goss?: LaneResult
  }
  cleaned_up?: boolean
  steps?: LifecycleStep[]
}

export async function fetchHealth(): Promise<{ status: string }> {
  const response = await fetch(`${API_BASE}/health`, { cache: 'no-store' })
  if (!response.ok) throw new Error(`health ${response.status}`)
  return response.json() as Promise<{ status: string }>
}

export async function fetchRun(runId: string): Promise<RunPayload> {
  const response = await fetch(`${API_BASE}/api/runs/${runId}`, { cache: 'no-store' })
  if (!response.ok) throw new Error(`run ${response.status}`)
  return response.json() as Promise<RunPayload>
}

export async function runScenario(body: {
  engine: string
  region: string
  scenario: string
  flavor: string
}): Promise<{ status: number; payload: RunPayload }> {
  const response = await fetch(`${API_BASE}/api/runs`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-Mock-Scenario': body.scenario,
    },
    body: JSON.stringify(body),
  })
  const payload = (await response.json()) as RunPayload
  return { status: response.status, payload }
}
