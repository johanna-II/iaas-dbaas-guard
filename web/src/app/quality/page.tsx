import quality from '../../../public/quality.json'

const MODES = [
  {
    name: 'Mock',
    where: 'Web UI, Worker API, Flask mock, CLI --mode mock',
    what: 'Simulated IaaS/DBaaS state. Mock Tempest keys catalog rows off the scenario. Mock goss evaluates the engine spec against mock DBaaS and VM state. Web and Worker stay mock-only.',
  },
  {
    name: 'Docker live',
    where: 'CLI --mode live --target docker',
    what: 'Local stand-in with sshd plus PostgreSQL or MySQL. Real goss over SSH. Tempest is skipped because Docker is a goss stand-in.',
  },
  {
    name: 'Live Tempest',
    where: 'Documented operator path; CLI tempest-preflight',
    what: 'Requires an existing OpenStack cloud, a tempest binary, and OS_* credentials. Preflight reports readiness and creates no resources.',
  },
  {
    name: 'OCI',
    where: 'Deferred',
    what: 'This release creates no cloud account or resource.',
  },
]

const GUARANTEES = [
  'A mock cycle records tempest-api, create-dbaas, wait-stable, find-vm, goss-validate, and cleanup.',
  'The UI reports Tempest lane status and goss lane status separately.',
  'Each rail step shows a name and pass, fail, or skip text, with color as a second signal.',
  'Topology shows the DBaaS id, engine, network, port, VM id, and why they matched.',
  'tempest-fail names identity.issue_token. goss is skipped. Cleanup still runs.',
  'goss-fail names the failed check: pg_isready or mysqladmin ping. Cleanup still runs.',
  'DB dependency checks stay separate from harness checks tcp:2222 and sshd.',
  'A mock Tempest result is labeled mock-simulated and is not a real Tempest cloud run.',
  'This web UI is mock-only. The Worker opens no SSH and runs no Tempest suite.',
  'Docker live is the path that runs the real goss binary over SSH, from the CLI.',
]

const CI_ROWS = [
  {
    name: 'ci.yml',
    runs: 'ruff, mypy, mock pytest including tests/performance, coverage ≥ 80%',
    skips: 'tests/live, Worker behavior, web UI, live Tempest',
  },
  {
    name: 'frontend-ci.yml',
    runs: 'type-check, lint, Next.js build',
    skips: 'Browser e2e and visual flows',
  },
  {
    name: 'security.yml',
    runs: 'bandit, pip-audit, detect-secrets, tests/security',
    skips: 'Application e2e',
  },
  {
    name: 'live-docker.yml',
    runs: 'Optional CLI Docker live for postgres and mysql',
    skips: 'Default pull-request CI; live Tempest',
  },
]

const GAPS = [
  'Worker TypeScript lifecycle and scenario handling have no automated behavior tests.',
  'The Next.js UI has no browser e2e suite. Frontend CI stops at type-check, lint, and build.',
  'Live Tempest is preflight only. No job executes the Tempest suite against OpenStack.',
  'tests/live sits outside default CI. Docker live depends on the optional workflow or a local daemon.',
  'Mock Tempest keys off the scenario. POST /api/tempest/validate does not call the catalog HTTP paths.',
  'quality.json is a checked-in collect-only inventory. It is not a live CI badge.',
]

export default function QualityPage() {
  return (
    <div className="container-wide space-y-4 py-6">
      <section className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="eyebrow">§ Quality</p>
          <h1 className="mt-1 text-3xl md:text-4xl">Test inventory</h1>
          <p className="mt-2 max-w-2xl text-sm text-fg-secondary">
            Snapshot of the harness test layers. Counts come from the checked-in inventory file, collected with pytest
            --collect-only. This page records inventory, strategy, and known gaps. The web run is mock-only. Docker live
            stays on the CLI. Live Tempest is a documented path.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <span className="badge-neutral">{quality.totalTests} tests</span>
          <span className="badge-neutral font-mono">{quality.commit}</span>
        </div>
      </section>
      <div className="grid gap-3 md:grid-cols-3">
        <div className="panel p-4">
          <p className="eyebrow">total</p>
          <p className="mt-2 num text-3xl">{quality.totalTests}</p>
        </div>
        {quality.layers.map((layer) => (
          <div key={layer.key} className="panel p-4">
            <p className="eyebrow">{layer.label}</p>
            <p className="mt-2 num text-3xl">{layer.count}</p>
            <p className="mt-1 font-mono text-[11px] text-fg-muted">{layer.path}</p>
          </div>
        ))}
      </div>

      <section className="panel" aria-labelledby="strategy-heading">
        <div className="panel-header">
          <h2 id="strategy-heading" className="text-lg">
            Test strategy
          </h2>
        </div>
        <div className="space-y-3 p-4 text-sm leading-6 text-fg-secondary">
          <p>
            The suite pins the six-step mock rail and keeps Tempest and goss as separate lanes. Unit tests cover the
            lifecycle and the mock oracles. Integration tests drive Flask. Contract tests keep OpenAPI aligned with Flask
            and Worker routes. Performance tests budget in-process mock latency. Security tests scan for secrets and
            check redaction.
          </p>
          <p>
            Mock Tempest loads <span className="font-mono text-[13px]">specs/tempest/catalog.yaml</span> and keys pass or
            fail off the scenario. Mock goss loads the engine YAML and evaluates checks against mock DBaaS and VM state.
            Docker live is the path that executes real goss.
          </p>
        </div>
      </section>

      <section className="panel overflow-hidden" aria-labelledby="ci-heading">
        <div className="panel-header">
          <h2 id="ci-heading" className="text-lg">
            CI vs inventory
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table">
            <caption className="sr-only">What CI runs compared with the checked-in inventory</caption>
            <thead>
              <tr>
                <th scope="col">workflow</th>
                <th scope="col">runs</th>
                <th scope="col">outside this gate</th>
              </tr>
            </thead>
            <tbody>
              {CI_ROWS.map((row) => (
                <tr key={row.name}>
                  <th scope="row" className="font-mono text-[13px]">
                    {row.name}
                  </th>
                  <td>{row.runs}</td>
                  <td>{row.skips}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="border-t border-line px-4 py-2 text-[11px] text-fg-muted">
          Inventory counts collected cases. They do not report the latest workflow conclusion. generatedAt{' '}
          {quality.generatedAt}.
        </p>
      </section>

      <section className="panel overflow-hidden" aria-labelledby="modes-heading">
        <div className="panel-header">
          <h2 id="modes-heading" className="text-lg">
            Mock vs live paths
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table">
            <caption className="sr-only">Execution modes and what each one actually runs</caption>
            <thead>
              <tr>
                <th scope="col">mode</th>
                <th scope="col">where it runs</th>
                <th scope="col">what it guarantees</th>
              </tr>
            </thead>
            <tbody>
              {MODES.map((mode) => (
                <tr key={mode.name}>
                  <th scope="row">{mode.name}</th>
                  <td>{mode.where}</td>
                  <td>{mode.what}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel" aria-labelledby="guarantee-heading">
        <div className="panel-header">
          <h2 id="guarantee-heading" className="text-lg">
            Harness guarantees
          </h2>
        </div>
        <ul className="list-disc space-y-2 px-8 py-4 text-sm text-fg-secondary">
          {GUARANTEES.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>

      <section className="panel" aria-labelledby="gaps-heading">
        <div className="panel-header">
          <h2 id="gaps-heading" className="text-lg">
            Known gaps
          </h2>
        </div>
        <ul className="list-disc space-y-2 px-8 py-4 text-sm text-fg-secondary">
          {GAPS.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>
    </div>
  )
}
