export const ENGINES = ['postgres-public', 'postgres-private', 'mysql-public', 'mysql-private', 'mysql-ha'] as const
export const REGIONS = ['kr', 'jp', 'us', 'eu'] as const
export const FLAVORS = ['db.small', 'db.medium'] as const

export const LIFECYCLE_STEPS = [
  { name: 'tempest-api', label: 'tempest-api', expected: 'Tempest API checks pass' },
  { name: 'create-dbaas', label: 'create-dbaas', expected: 'instance created' },
  { name: 'wait-stable', label: 'wait-stable', expected: 'STABLE' },
  { name: 'find-vm', label: 'find-vm', expected: 'VM found' },
  { name: 'goss-validate', label: 'goss-validate', expected: 'Failed: 0' },
  { name: 'cleanup', label: 'cleanup', expected: 'instance and VM deleted' },
] as const

export type ScenarioId =
  | 'ok'
  | 'provision-fail'
  | 'connect-fail'
  | 'slow'
  | 'quota'
  | 'iaas-missing'
  | 'goss-fail'
  | 'tempest-fail'

export type ScenarioChoice = {
  id: ScenarioId
  description: string
  expectedStop: string | null
  expectedEnd: string
}

export const SCENARIOS: ScenarioChoice[] = [
  {
    id: 'ok',
    description: 'DBaaS reaches STABLE, VM is found, goss reports Failed: 0',
    expectedStop: null,
    expectedEnd: 'Tempest pass; STABLE, VM found, goss Failed: 0; cleanup',
  },
  {
    id: 'provision-fail',
    description: 'DBaaS ends in FAIL_TO_CREATE',
    expectedStop: 'wait-stable',
    expectedEnd: 'fail at wait-stable: FAIL_TO_CREATE',
  },
  {
    id: 'connect-fail',
    description: 'DBaaS ends in FAIL_TO_CONNECT',
    expectedStop: 'wait-stable',
    expectedEnd: 'fail at wait-stable: FAIL_TO_CONNECT',
  },
  {
    id: 'slow',
    description: 'Provisioning takes extra polls before STABLE',
    expectedStop: null,
    expectedEnd: 'Tempest pass after extra polls: STABLE, VM found, Failed: 0',
  },
  {
    id: 'quota',
    description: 'Create is rejected with HTTP 429',
    expectedStop: 'create-dbaas',
    expectedEnd: 'fail at create-dbaas: HTTP 429',
  },
  {
    id: 'iaas-missing',
    description: 'DBaaS is STABLE but no matching IaaS VM exists',
    expectedStop: 'find-vm',
    expectedEnd: 'fail at find-vm: missing VM',
  },
  {
    id: 'goss-fail',
    description: 'goss fails pg_isready or mysqladmin ping; cleanup still runs',
    expectedStop: 'goss-validate',
    expectedEnd: 'Tempest pass; fail at goss-validate: pg_isready or mysqladmin ping; cleanup runs',
  },
  {
    id: 'tempest-fail',
    description: 'Tempest identity.issue_token fails; goss is skipped; cleanup still runs',
    expectedStop: 'tempest-api',
    expectedEnd: 'fail at tempest-api: identity.issue_token; goss skipped',
  },
]

export function scenarioById(id: string): ScenarioChoice {
  return SCENARIOS.find((item) => item.id === id) ?? SCENARIOS[0]
}

export function expectedStopLabel(scenario: ScenarioChoice): string {
  return scenario.expectedStop ? `stops at ${scenario.expectedStop}` : 'completes all six steps'
}

export function specForEngine(engine: string): string {
  return engine.startsWith('postgres') || engine === '5633' || engine === '5715'
    ? 'specs/goss/postgres.yaml'
    : 'specs/goss/mysql.yaml'
}
