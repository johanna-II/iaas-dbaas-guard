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
  { id: 'ok', description: 'DBaaS reaches STABLE, VM is found, goss reports Failed: 0', expectedStop: null, expectedEnd: 'Tempest pass; STABLE, VM found, goss Failed: 0; cleanup' },
  { id: 'provision-fail', description: 'DBaaS ends in FAIL_TO_CREATE', expectedStop: 'wait-stable', expectedEnd: 'fail at wait-stable: FAIL_TO_CREATE' },
  { id: 'connect-fail', description: 'DBaaS ends in FAIL_TO_CONNECT', expectedStop: 'wait-stable', expectedEnd: 'fail at wait-stable: FAIL_TO_CONNECT' },
  { id: 'slow', description: 'Provisioning takes extra polls before STABLE', expectedStop: null, expectedEnd: 'Tempest pass after extra polls: STABLE, VM found, Failed: 0' },
  { id: 'quota', description: 'Create is rejected with HTTP 429', expectedStop: 'create-dbaas', expectedEnd: 'fail at create-dbaas: HTTP 429' },
  { id: 'iaas-missing', description: 'DBaaS is STABLE but no matching IaaS VM exists', expectedStop: 'find-vm', expectedEnd: 'fail at find-vm: missing VM' },
  { id: 'goss-fail', description: 'goss fails pg_isready or mysqladmin ping; cleanup still runs', expectedStop: 'goss-validate', expectedEnd: 'Tempest pass; fail at goss-validate: pg_isready or mysqladmin ping; cleanup runs' },
  { id: 'tempest-fail', description: 'Tempest identity.issue_token fails; goss is skipped; cleanup still runs', expectedStop: 'tempest-api', expectedEnd: 'fail at tempest-api: identity.issue_token; goss skipped' },
]

const MOCK_GOSS_NOTE =
  'This web run is mock. The Worker does not open SSH and does not run the goss binary. Real goss over SSH is CLI Docker or CLI GCP live. Check results are evaluated from the engine spec against mock DBaaS and VM state.'

const MOCK_TEMPEST_NOTE =
  'This web run is mock. The Worker does not execute the Tempest suite and does not talk to an OpenStack cloud. Mock Tempest loads the bounded catalog and keys pass or fail off the scenario. tempest-fail fails identity.issue_token. The simulator does not call POST /api/identity/tokens. A mock run is not a real Tempest cloud run.'

const LIFECYCLE_EXPECTED: Record<string, string> = {
  'tempest-api': 'Tempest API checks pass',
  'create-dbaas': 'instance created',
  'wait-stable': 'STABLE',
  'find-vm': 'VM found',
  'goss-validate': 'Failed: 0',
  cleanup: 'instance and VM deleted',
}

const TEMPEST_CHECKS = [
  { id: 'identity.issue_token', title: 'Identity token', service: 'identity', method: 'POST', path: '/api/identity/tokens', expected: 'token issued' },
  { id: 'compute.servers_list', title: 'Compute servers list', service: 'compute', method: 'GET', path: '/api/iaas/instances', expected: 'servers listed' },
  { id: 'network.api_available', title: 'Network API', service: 'network', method: 'GET', path: '/api/network', expected: 'network api reachable' },
  { id: 'dbaas.engine_catalog', title: 'DBaaS engine catalog', service: 'dbaas', method: 'GET', path: '/api/engines', expected: 'engines listed' },
  { id: 'control.health', title: 'Control-plane health', service: 'control', method: 'GET', path: '/health', expected: 'health ok' },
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

type GossCheck = {
  id: string
  title: string
  spec: string
  expected: string
  actual: string
  status: 'pass' | 'fail'
  kind: 'dependency' | 'harness'
  resource: 'command' | 'port' | 'process'
}

function specForFamily(family: string): string {
  return family === 'postgresql' ? 'specs/goss/postgres.yaml' : 'specs/goss/mysql.yaml'
}

function simulateTempest(scenario: string) {
  const checks = TEMPEST_CHECKS.map((item) => {
    const failed = scenario === 'tempest-fail' && item.id === 'identity.issue_token'
    return {
      ...item,
      spec: 'specs/tempest/catalog.yaml',
      actual: failed ? 'token rejected' : item.expected,
      status: failed ? 'fail' : 'pass',
    }
  })
  const failedIds = checks.filter((item) => item.status === 'fail').map((item) => item.id)
  return {
    failed: failedIds.length,
    count: checks.length,
    spec: 'specs/tempest/catalog.yaml',
    conf: 'specs/tempest/tempest.conf',
    checks,
    simulated: true,
    cloud: false,
    mode: 'mock-simulated',
    note: MOCK_TEMPEST_NOTE,
    failed_check: failedIds[0] || null,
  }
}

function lanesOf(tempestFailed: number | null, tempestChecks: unknown[], gossFailed: number | null, gossChecks: unknown[]) {
  const tempestStatus = tempestFailed ? 'fail' : tempestChecks.length ? 'pass' : 'skip'
  const gossStatus = gossFailed ? 'fail' : gossChecks.length ? 'pass' : 'skip'
  return {
    tempest: {
      status: tempestStatus,
      mode: 'mock-simulated',
      failed: tempestFailed,
      simulated: true,
      note: MOCK_TEMPEST_NOTE,
    },
    goss: {
      status: gossStatus,
      mode: 'mock-simulated',
      failed: gossFailed,
      simulated: true,
      note: MOCK_GOSS_NOTE,
    },
  }
}

function simulateGoss(family: string, scenario: string, instanceStatus: string, vmId: string | null) {
  const spec = specForFamily(family)
  const readyId = family === 'postgresql' ? 'postgres-ready' : 'mysql-ping'
  const readyTitle = family === 'postgresql' ? 'pg_isready' : 'mysqladmin ping'
  const selectId = family === 'postgresql' ? 'postgres-select' : 'mysql-select'
  const stable = instanceStatus === 'STABLE'
  const vmPresent = Boolean(vmId)
  const readyOk = stable && scenario !== 'goss-fail'
  const checks: GossCheck[] = [
    { id: readyId, title: readyTitle, spec, expected: 'exit-status 0', actual: readyOk ? 'exit-status 0' : 'exit-status 1', status: readyOk ? 'pass' : 'fail', kind: 'dependency', resource: 'command' },
    { id: selectId, title: 'SELECT 1', spec, expected: 'exit-status 0', actual: stable ? 'exit-status 0' : 'exit-status 1', status: stable ? 'pass' : 'fail', kind: 'dependency', resource: 'command' },
    { id: 'tcp:2222', title: 'tcp:2222', spec, expected: 'listening true', actual: vmPresent ? 'listening true' : 'listening false', status: vmPresent ? 'pass' : 'fail', kind: 'harness', resource: 'port' },
    { id: 'sshd', title: 'sshd', spec, expected: 'running true', actual: vmPresent ? 'running true' : 'running false', status: vmPresent ? 'pass' : 'fail', kind: 'harness', resource: 'process' },
  ]
  const failed = checks.filter((item) => item.status === 'fail').length
  const lines = checks.map((item) => {
    const kind = item.id.startsWith('tcp:') ? 'Port' : item.id === 'sshd' ? 'Process' : 'Command'
    const attr = item.id.startsWith('tcp:') ? 'listening' : item.id === 'sshd' ? 'running' : 'exit-status'
    const expectedToken = item.expected.endsWith('0') ? '0' : 'true'
    if (item.status === 'pass') return `${kind}: ${item.id}: ${attr}: matches expectation: [${expectedToken}]`
    const found = item.actual.endsWith('1') ? '1' : 'false'
    return `${kind}: ${item.id}: ${attr}: doesn't match, expected: [${expectedToken}] found: [${found}]`
  })
  lines.push(`Count: ${checks.length}, Failed: ${failed}, Skipped: 0`)
  return {
    failed,
    count: checks.length,
    output: `${lines.join('\n')}\n`,
    vmId,
    spec,
    checks,
    simulated: true,
    ssh: false,
    note: MOCK_GOSS_NOTE,
  }
}

function railStep(name: string, status: string, detail: string, actual?: string) {
  return {
    name,
    status,
    detail,
    expected: LIFECYCLE_EXPECTED[name] || '',
    actual: actual ?? detail,
  }
}

function skipStep(name: string, reason: string) {
  return railStep(name, 'skip', reason, reason)
}

function topology(engine: Engine, extra: Record<string, unknown> = {}) {
  return {
    mode: 'mock',
    engine: engine.engineId,
    engine_alias: engine.alias,
    family: engine.family,
    engine_port: engine.port,
    goss_spec: specForFamily(engine.family),
    goss_mode: 'mock-simulated',
    goss_simulated: true,
    goss_note: MOCK_GOSS_NOTE,
    tempest_spec: 'specs/tempest/catalog.yaml',
    tempest_conf: 'specs/tempest/tempest.conf',
    tempest_mode: 'mock-simulated',
    tempest_simulated: true,
    tempest_note: MOCK_TEMPEST_NOTE,
    ...extra,
  }
}

function tempestFields(tempest: ReturnType<typeof simulateTempest>) {
  return {
    tempest_failed: tempest.failed,
    tempest_checks: tempest.checks,
    tempest_spec: tempest.spec,
    tempest_conf: tempest.conf,
  }
}

function runCycle(body: Record<string, unknown>) {
  const scenario = String(body.scenario || 'ok')
  const engineKey = String(body.engine || 'postgres-public')
  const engine = resolveEngine(engineKey)
  const steps: Array<Record<string, unknown>> = []
  if (!engine) {
    return { ok: false, error: 'unknown engine', steps, scenario, engine: engineKey }
  }
  const region = String(body.region || 'kr')
  const flavor = String(body.flavor || 'db.small')
  const networkType = String(body.networkType || engine.networkType)
  const tempest = simulateTempest(scenario)
  if (tempest.failed) {
    const failedNames = tempest.checks.filter((item) => item.status === 'fail').map((item) => item.id)
    const detail = `Failed: ${tempest.failed} (${failedNames.join(', ')})`
    steps.push(railStep('tempest-api', 'fail', detail, detail))
    steps.push(skipStep('create-dbaas', 'skipped after earlier stop'))
    steps.push(skipStep('wait-stable', 'skipped after earlier stop'))
    steps.push(skipStep('find-vm', 'skipped after earlier stop'))
    steps.push(skipStep('goss-validate', 'skipped after earlier stop'))
    steps.push(skipStep('cleanup', 'nothing created'))
    return {
      ok: false,
      error: detail,
      steps,
      scenario,
      region,
      flavor,
      network_type: networkType,
      cleaned_up: true,
      lanes: lanesOf(tempest.failed, tempest.checks, null, []),
      ...tempestFields(tempest),
      ...topology(engine),
    }
  }
  steps.push(railStep('tempest-api', 'pass', 'Tempest API checks pass', 'Tempest API checks pass'))
  if (scenario === 'quota') {
    steps.push(railStep('create-dbaas', 'fail', 'HTTP 429 quota exceeded', 'HTTP 429'))
    steps.push(skipStep('wait-stable', 'skipped after earlier stop'))
    steps.push(skipStep('find-vm', 'skipped after earlier stop'))
    steps.push(skipStep('goss-validate', 'skipped after earlier stop'))
    steps.push(skipStep('cleanup', 'nothing created'))
    return {
      ok: false,
      error: 'dbaas quota exceeded',
      steps,
      scenario,
      region,
      flavor,
      network_type: networkType,
      cleaned_up: true,
      lanes: lanesOf(0, tempest.checks, null, []),
      ...tempestFields(tempest),
      ...topology(engine),
    }
  }
  const instance: Instance = {
    instanceId: crypto.randomUUID(),
    instanceName: `guard-${engine.engineId}`,
    engineId: engine.engineId,
    engineAlias: engine.alias,
    family: engine.family,
    flavor,
    networkType,
    region,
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
  steps.push(railStep('create-dbaas', 'pass', instance.instanceId, 'instance created'))
  let current = instance
  for (let i = 0; i < 8; i += 1) {
    current = advance(current)
    if (current.instanceStatus === 'STABLE' || current.instanceStatus.startsWith('FAIL_')) break
  }
  const base = {
    scenario,
    region: current.region,
    flavor: current.flavor,
    network_type: current.networkType,
    dbaas_id: current.instanceId,
    dbaas_name: current.instanceName,
    dbaas_status: current.instanceStatus,
    vm_id: current.vmId,
    public_ip: current.publicIp,
    private_ip: current.privateIp,
  }
  if (current.instanceStatus === 'FAIL_TO_CREATE' || current.instanceStatus === 'FAIL_TO_CONNECT') {
    steps.push(railStep('wait-stable', 'fail', current.instanceStatus, current.instanceStatus))
    steps.push(skipStep('find-vm', 'skipped after earlier stop'))
    steps.push(skipStep('goss-validate', 'skipped after earlier stop'))
    if (current.vmId) vms.delete(current.vmId)
    instances.delete(current.instanceId)
    steps.push(railStep('cleanup', 'pass', current.instanceId, 'instance and VM deleted'))
    return {
      ok: false,
      error: `dbaas instance ${current.instanceStatus}`,
      steps,
      cleaned_up: true,
      lanes: lanesOf(0, tempest.checks, null, []),
      ...tempestFields(tempest),
      ...topology(engine, base),
    }
  }
  steps.push(railStep('wait-stable', 'pass', 'STABLE', 'STABLE'))
  if (!current.vmId) {
    steps.push(railStep('find-vm', 'fail', 'missing', 'missing'))
    steps.push(skipStep('goss-validate', 'skipped after earlier stop'))
    instances.delete(current.instanceId)
    steps.push(railStep('cleanup', 'pass', current.instanceId, 'instance and VM deleted'))
    return {
      ok: false,
      error: 'no IaaS VM matched the DBaaS dependency',
      steps,
      cleaned_up: true,
      lanes: lanesOf(0, tempest.checks, null, []),
      ...tempestFields(tempest),
      ...topology(engine, { ...base, vm_id: null }),
    }
  }
  const matchReason = 'IaaS VM dbaasInstanceId matched the DBaaS instanceId'
  steps.push(railStep('find-vm', 'pass', current.vmId, matchReason))
  const goss = simulateGoss(engine.family, scenario, current.instanceStatus, current.vmId)
  if (current.vmId) vms.delete(current.vmId)
  instances.delete(current.instanceId)
  const failedNames = goss.checks.filter((item) => item.status === 'fail').map((item) => item.id)
  if (goss.failed) {
    const detail = `Failed: ${goss.failed} (${failedNames.join(', ')})`
    steps.push(railStep('goss-validate', 'fail', detail, detail))
    steps.push(railStep('cleanup', 'pass', current.instanceId, 'instance and VM deleted'))
    return {
      ok: false,
      error: detail,
      steps,
      cleaned_up: true,
      goss_failed: goss.failed,
      goss_output: goss.output,
      goss_checks: goss.checks,
      match_reason: matchReason,
      lanes: lanesOf(0, tempest.checks, goss.failed, goss.checks),
      ...tempestFields(tempest),
      ...topology(engine, base),
    }
  }
  steps.push(railStep('goss-validate', 'pass', 'Failed: 0', 'Failed: 0'))
  steps.push(railStep('cleanup', 'pass', current.instanceId, 'instance and VM deleted'))
  return {
    ok: true,
    steps,
    cleaned_up: true,
    goss_failed: 0,
    goss_output: goss.output,
    goss_checks: goss.checks,
    match_reason: matchReason,
    lanes: lanesOf(0, tempest.checks, 0, goss.checks),
    ...tempestFields(tempest),
    ...topology(engine, base),
  }
}

const app = new Hono()
app.use('*', cors())

app.get('/health', (c) => c.json({ status: 'ok', service: 'iaas-dbaas-guard-mock', mode: 'mock' }))
app.get('/api/health', (c) => c.json({ status: 'ok', service: 'iaas-dbaas-guard-mock', mode: 'mock' }))
app.get('/api/engines', (c) => c.json({ engines: ENGINES, regions: ['kr', 'jp', 'us', 'eu'], flavors: ['db.small', 'db.medium'] }))
app.get('/api/scenarios', (c) => c.json({ scenarios: SCENARIOS }))
app.get('/api/tempest/catalog', (c) =>
  c.json({
    suite: 'iaas-dbaas-guard.smoke',
    spec: 'specs/tempest/catalog.yaml',
    conf: 'specs/tempest/tempest.conf',
    checks: TEMPEST_CHECKS,
    simulated: true,
    note: MOCK_TEMPEST_NOTE,
  }),
)
app.post('/api/tempest/validate', async (c) => {
  const body = (await c.req.json<Record<string, unknown>>().catch(() => ({}))) as Record<string, unknown>
  const scenario = scenarioOf(c, typeof body.scenario === 'string' ? body.scenario : undefined)
  const simulated = simulateTempest(scenario)
  return c.json({
    header: header(simulated.failed === 0, simulated.failed === 0 ? 'SUCCESS' : 'tempest mock failed'),
    ...simulated,
  })
})
app.post('/api/identity/tokens', async (c) => {
  const body = (await c.req.json<Record<string, unknown>>().catch(() => ({}))) as Record<string, unknown>
  const scenario = scenarioOf(c, typeof body.scenario === 'string' ? body.scenario : undefined)
  if (scenario === 'tempest-fail') {
    return c.json({ header: header(false, 'token rejected', 401), simulated: true, cloud: false, note: MOCK_TEMPEST_NOTE }, 401)
  }
  return c.json({
    header: header(true, 'SUCCESS'),
    token: { id: 'mock-token', expires: 'mock' },
    simulated: true,
    cloud: false,
    note: MOCK_TEMPEST_NOTE,
  })
})
app.get('/api/network', (c) =>
  c.json({
    header: header(true, 'SUCCESS'),
    networks: [{ id: 'mock-net', name: 'Default Network' }],
    simulated: true,
    cloud: false,
    note: MOCK_TEMPEST_NOTE,
  }),
)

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
  const simulated = simulateGoss(instance.family, instance.scenario, instance.instanceStatus, instance.vmId)
  return c.json({
    header: header(simulated.failed === 0, simulated.failed === 0 ? 'SUCCESS' : 'goss failed'),
    ...simulated,
  })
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
