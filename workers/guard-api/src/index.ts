import { Hono } from 'hono'
import { cors } from 'hono/cors'

type Engine = {
  engineId: string
  alias: string
  family: string
  networkType: string
  port: number
  description: string
}

type Instance = {
  instanceId: string
  instanceName: string
  engineId: string
  engineAlias: string
  family: string
  flavor: string
  networkType: string
  region: string
  scenario: string
  instanceStatus: string
  progressStatus: string
  vmId: string | null
  publicIp: string | null
  privateIp: string | null
  polls: number
  createdAt: string
}

type Vm = {
  id: string
  name: string
  dbaasInstanceId: string
  status: string
  region: string
  publicIp: string
  privateIp: string
}

const ENGINES: Engine[] = [
  { engineId: 'postgres-public', alias: '5633', family: 'postgresql', networkType: 'PUBLIC', port: 5432, description: 'PostgreSQL with a public endpoint' },
  { engineId: 'postgres-private', alias: '5715', family: 'postgresql', networkType: 'PRIVATE', port: 5432, description: 'PostgreSQL with a private endpoint' },
  { engineId: 'mysql-public', alias: '5719', family: 'mysql', networkType: 'PUBLIC', port: 3306, description: 'MySQL with a public endpoint' },
  { engineId: 'mysql-private', alias: '5726', family: 'mysql', networkType: 'PRIVATE', port: 3306, description: 'MySQL with a private endpoint' },
  { engineId: 'mysql-ha', alias: '8018', family: 'mysql', networkType: 'PUBLIC', port: 3306, description: 'MySQL high-availability pair' },
]

const SCENARIOS = [
  { id: 'ok', description: 'DBaaS reaches STABLE, VM is found, goss reports Failed: 0' },
  { id: 'provision-fail', description: 'DBaaS ends in FAIL_TO_CREATE' },
  { id: 'connect-fail', description: 'DBaaS ends in FAIL_TO_CONNECT' },
  { id: 'slow', description: 'Provisioning takes extra polls before STABLE' },
  { id: 'quota', description: 'Create is rejected with HTTP 429' },
  { id: 'iaas-missing', description: 'DBaaS is STABLE but no matching IaaS VM exists' },
  { id: 'goss-fail', description: 'SSH/goss runs but reports Failed: 1' },
]

const OPENAPI = `openapi: 3.0.3
info:
  title: iaas-dbaas-guard mock API
  version: 0.1.0
paths:
  /health:
    get:
      summary: Liveness
      responses:
        "200":
          description: Service is up
`

const instances = new Map<string, Instance>()
const vms = new Map<string, Vm>()
const runs = new Map<string, Record<string, unknown>>()
let ipSeq = 10

function header(ok: boolean, message: string, code = 0) {
  return { isSuccessful: ok, resultCode: ok ? 0 : code, resultMessage: message }
}

function resolveEngine(value: string): Engine | undefined {
  return ENGINES.find((engine) => engine.engineId === value || engine.alias === value)
}

function scenarioOf(c: { req: { header: (name: string) => string | undefined; query: (name: string) => string | undefined } }, bodyScenario?: string): string {
  const raw = c.req.header('X-Mock-Scenario') || c.req.query('scenario') || bodyScenario || 'ok'
  return SCENARIOS.some((item) => item.id === raw) ? raw : 'ok'
}

function serialize(instance: Instance) {
  const endpoints = []
  if (instance.publicIp) endpoints.push({ type: 'PUBLIC', ipAddress: instance.publicIp })
  if (instance.privateIp) endpoints.push({ type: 'PRIVATE', ipAddress: instance.privateIp })
  return {
    instanceId: instance.instanceId,
    instanceName: instance.instanceName,
    engineId: instance.engineId,
    engineAlias: instance.engineAlias,
    family: instance.family,
    flavor: instance.flavor,
    networkType: instance.networkType,
    region: instance.region,
    scenario: instance.scenario,
    instanceStatus: instance.instanceStatus,
    progressStatus: instance.progressStatus,
    vmId: instance.vmId,
    endpoints,
    createdAt: instance.createdAt,
  }
}

function serializeVm(vm: Vm) {
  return {
    id: vm.id,
    name: vm.name,
    dbaasInstanceId: vm.dbaasInstanceId,
    status: vm.status,
    region: vm.region,
    addresses: {
      'Default Network': [
        { 'OS-EXT-IPS:type': 'floating', addr: vm.publicIp },
        { 'OS-EXT-IPS:type': 'fixed', addr: vm.privateIp },
      ],
    },
  }
}

function advance(instance: Instance): Instance {
  if (['STABLE', 'FAIL_TO_CREATE', 'FAIL_TO_CONNECT', 'DELETED'].includes(instance.instanceStatus)) {
    return instance
  }
  instance.polls += 1
  if (instance.scenario === 'provision-fail' && instance.polls >= 2) {
    instance.instanceStatus = 'FAIL_TO_CREATE'
    instance.progressStatus = 'NONE'
    return instance
  }
  if (instance.scenario === 'connect-fail' && instance.polls >= 2) {
    instance.instanceStatus = 'FAIL_TO_CONNECT'
    instance.progressStatus = 'NONE'
    return instance
  }
  const needed = instance.scenario === 'slow' ? 5 : 2
  if (instance.polls < needed) {
    instance.instanceStatus = 'PROVISIONING'
    instance.progressStatus = 'CREATING'
    return instance
  }
  instance.instanceStatus = 'STABLE'
  instance.progressStatus = 'NONE'
  if (instance.scenario !== 'iaas-missing' && !instance.vmId) {
    ipSeq += 1
    const vmId = crypto.randomUUID()
    instance.vmId = vmId
    instance.publicIp = `203.0.113.${ipSeq}`
    instance.privateIp = `10.0.0.${ipSeq}`
    vms.set(vmId, {
      id: vmId,
      name: `vm-for-${instance.instanceName}`,
      dbaasInstanceId: instance.instanceId,
      status: 'ACTIVE',
      region: instance.region,
      publicIp: instance.publicIp,
      privateIp: instance.privateIp,
    })
  }
  return instance
}

function runCycle(body: Record<string, unknown>) {
  const scenario = String(body.scenario || 'ok')
  const engineKey = String(body.engine || 'postgres-public')
  const engine = resolveEngine(engineKey)
  const steps: Array<Record<string, unknown>> = []
  if (!engine) {
    return { ok: false, error: 'unknown engine', steps, scenario, engine: engineKey }
  }
  if (scenario === 'quota') {
    return { ok: false, error: 'dbaas quota exceeded', steps, scenario, engine: engine.engineId, cleaned_up: true }
  }
  const instance: Instance = {
    instanceId: crypto.randomUUID(),
    instanceName: `guard-${engine.engineId}`,
    engineId: engine.engineId,
    engineAlias: engine.alias,
    family: engine.family,
    flavor: String(body.flavor || 'db.small'),
    networkType: String(body.networkType || engine.networkType),
    region: String(body.region || 'kr'),
    scenario,
    instanceStatus: 'PENDING',
    progressStatus: 'CREATING',
    vmId: null,
    publicIp: null,
    privateIp: null,
    polls: 0,
    createdAt: new Date().toISOString(),
  }
  instances.set(instance.instanceId, instance)
  steps.push({ name: 'create-dbaas', status: 'ok', detail: instance.instanceId })
  let current = instance
  for (let i = 0; i < 8; i += 1) {
    current = advance(current)
    if (current.instanceStatus === 'STABLE' || current.instanceStatus.startsWith('FAIL_')) break
  }
  if (current.instanceStatus === 'FAIL_TO_CREATE' || current.instanceStatus === 'FAIL_TO_CONNECT') {
    steps.push({ name: 'wait-stable', status: 'fail', detail: current.instanceStatus })
    instances.delete(current.instanceId)
    return {
      ok: false,
      error: `dbaas instance ${current.instanceStatus}`,
      steps,
      scenario,
      engine: engine.engineId,
      dbaas_status: current.instanceStatus,
      cleaned_up: true,
      mode: 'mock',
    }
  }
  steps.push({ name: 'wait-stable', status: 'ok', detail: 'STABLE' })
  if (!current.vmId) {
    steps.push({ name: 'find-vm', status: 'fail', detail: 'missing' })
    instances.delete(current.instanceId)
    return { ok: false, error: 'no IaaS VM matched the DBaaS dependency', steps, scenario, engine: engine.engineId, cleaned_up: true, mode: 'mock' }
  }
  steps.push({ name: 'find-vm', status: 'ok', detail: current.vmId })
  const failed = scenario === 'goss-fail' ? 1 : 0
  const output = `Count: 4, Failed: ${failed}, Skipped: 0\n`
  if (current.vmId) vms.delete(current.vmId)
  instances.delete(current.instanceId)
  if (failed) {
    steps.push({ name: 'goss-validate', status: 'fail', detail: 'Failed: 1' })
    return { ok: false, error: 'goss Failed: 1', steps, scenario, engine: engine.engineId, goss_failed: 1, goss_output: output, cleaned_up: true, mode: 'mock', vm_id: current.vmId }
  }
  steps.push({ name: 'goss-validate', status: 'ok', detail: 'Failed: 0' })
  steps.push({ name: 'cleanup', status: 'ok', detail: current.instanceId })
  return {
    ok: true,
    mode: 'mock',
    scenario,
    engine: engine.engineId,
    engine_alias: engine.alias,
    region: current.region,
    flavor: current.flavor,
    network_type: current.networkType,
    dbaas_id: current.instanceId,
    dbaas_status: 'STABLE',
    vm_id: current.vmId,
    public_ip: current.publicIp,
    private_ip: current.privateIp,
    goss_failed: 0,
    goss_output: output,
    cleaned_up: true,
    steps,
  }
}

const app = new Hono()
app.use('*', cors())

app.get('/health', (c) => c.json({ status: 'ok', service: 'iaas-dbaas-guard-mock', mode: 'mock' }))
app.get('/api/health', (c) => c.json({ status: 'ok', service: 'iaas-dbaas-guard-mock', mode: 'mock' }))
app.get('/api/engines', (c) => c.json({ engines: ENGINES, regions: ['kr', 'jp', 'us', 'eu'], flavors: ['db.small', 'db.medium'] }))
app.get('/api/scenarios', (c) => c.json({ scenarios: SCENARIOS }))

app.post('/api/dbaas/instances', async (c) => {
  const body = (await c.req.json<Record<string, unknown>>().catch(() => ({}))) as Record<string, unknown>
  const scenario = scenarioOf(c, typeof body.scenario === 'string' ? body.scenario : undefined)
  if (scenario === 'quota') {
    return c.json({ header: header(false, 'quota exceeded', 429), error: 'quota' }, 429)
  }
  const engine = resolveEngine(String(body.engine || body.engineId || body.engineAlias || ''))
  if (!engine) return c.json({ header: header(false, 'unknown engine', 400) }, 400)
  const instance: Instance = {
    instanceId: crypto.randomUUID(),
    instanceName: String(body.instanceName || `guard-${engine.engineId}`),
    engineId: engine.engineId,
    engineAlias: engine.alias,
    family: engine.family,
    flavor: String(body.flavor || 'db.small'),
    networkType: String(body.networkType || engine.networkType),
    region: String(body.region || 'kr'),
    scenario,
    instanceStatus: 'PENDING',
    progressStatus: 'CREATING',
    vmId: null,
    publicIp: null,
    privateIp: null,
    polls: 0,
    createdAt: new Date().toISOString(),
  }
  instances.set(instance.instanceId, instance)
  return c.json({ header: header(true, 'SUCCESS'), instance: serialize(instance) }, 201)
})

app.get('/api/dbaas/instances', (c) => {
  const list = [...instances.values()].filter((item) => item.instanceStatus !== 'DELETED').map(serialize)
  return c.json({ header: header(true, 'SUCCESS'), instances: list })
})

app.get('/api/dbaas/instances/:instanceId', (c) => {
  const instance = instances.get(c.req.param('instanceId'))
  if (!instance || instance.instanceStatus === 'DELETED') return c.json({ header: header(false, 'not found', 404) }, 404)
  return c.json({ header: header(true, 'SUCCESS'), instance: serialize(instance) })
})

app.delete('/api/dbaas/instances/:instanceId', (c) => {
  const instance = instances.get(c.req.param('instanceId'))
  if (!instance) return c.json({ header: header(false, 'not found', 404) }, 404)
  instance.instanceStatus = 'DELETED'
  if (instance.vmId) vms.delete(instance.vmId)
  return c.json({ header: header(true, 'SUCCESS'), deleted: true })
})

app.get('/api/dbaas/instances/:instanceId/metadata', (c) => {
  const instance = instances.get(c.req.param('instanceId'))
  if (!instance || instance.instanceStatus === 'DELETED') return c.json({ header: header(false, 'not found', 404) }, 404)
  return c.json({ header: header(true, 'SUCCESS'), instance: serialize(advance(instance)) })
})

app.get('/api/iaas/instances', (c) => c.json({ header: header(true, 'SUCCESS'), servers: [...vms.values()].map(serializeVm) }))

app.get('/api/iaas/instances/:vmId', (c) => {
  const vm = vms.get(c.req.param('vmId'))
  if (!vm) return c.json({ header: header(false, 'not found', 404) }, 404)
  return c.json({ header: header(true, 'SUCCESS'), server: serializeVm(vm) })
})

app.post('/api/goss/validate', async (c) => {
  const body = await c.req.json<{ instanceId?: string }>().catch(() => ({ instanceId: '' }))
  const instance = instances.get(String(body.instanceId || ''))
  if (!instance || instance.instanceStatus === 'DELETED') return c.json({ header: header(false, 'not found', 404) }, 404)
  if (instance.instanceStatus !== 'STABLE') return c.json({ header: header(false, 'instance is not STABLE', 409) }, 409)
  if (instance.scenario === 'iaas-missing' || !instance.vmId) return c.json({ header: header(false, 'iaas vm missing', 409) }, 409)
  const failed = instance.scenario === 'goss-fail' ? 1 : 0
  const output = `Count: 4, Failed: ${failed}, Skipped: 0\n`
  return c.json({ header: header(failed === 0, failed === 0 ? 'SUCCESS' : 'goss failed'), failed, count: 4, output, vmId: instance.vmId })
})

app.post('/api/runs', async (c) => {
  const body = (await c.req.json<Record<string, unknown>>().catch(() => ({}))) as Record<string, unknown>
  const result = runCycle(body)
  const runId = crypto.randomUUID()
  const payload = { runId, ...result }
  runs.set(runId, payload)
  return c.json(payload, result.ok ? 200 : 409)
})

app.get('/api/runs/:runId', (c) => {
  const payload = runs.get(c.req.param('runId'))
  if (!payload) return c.json({ error: 'not found' }, 404)
  return c.json(payload)
})

app.get('/openapi.yaml', (c) => c.text(OPENAPI, 200, { 'content-type': 'application/yaml' }))

export default app
