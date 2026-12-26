export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, '') || 'https://guard-api.janetheglory.workers.dev'

export type RunPayload = {
  runId?: string
  ok: boolean
  mode?: string
  scenario?: string
  engine?: string
  error?: string | null
  goss_failed?: number | null
  goss_output?: string
  dbaas_status?: string | null
  vm_id?: string | null
  public_ip?: string | null
  cleaned_up?: boolean
  steps?: Array<{ name: string; status: string; detail?: string }>
}

export async function fetchHealth(): Promise<{ status: string }> {
  const response = await fetch(`${API_BASE}/health`, { cache: 'no-store' })
  if (!response.ok) throw new Error(`health ${response.status}`)
  return response.json() as Promise<{ status: string }>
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
