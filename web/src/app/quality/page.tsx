import Link from 'next/link'
import LiveGossSample from '@/components/LiveGossSample'
import quality from '../../../public/quality.json'
import liveSample from '../../../public/live-sample.json'

const SUITES = [
  {
    name: 'Tempest BVT',
    catalog: 'specs/tempest/catalog.yaml',
    scope: 'Five bounded control-plane rows: identity.issue_token, compute.servers_list, network.api_available, dbaas.engine_catalog, control.health.',
    role: 'IaaS / API Pre-QA. A named fail stops the cycle before guest checks.',
  },
  {
    name: 'goss guest BVT, mock and Docker',
    catalog: 'specs/goss/postgres.yaml · mysql.yaml',
    scope: 'Engine ready and query checks, plus harness checks tcp:2222 and sshd.',
    role: 'Guest Pre-QA after the DBaaS dependency exists. Database checks stay separate from SSH harness checks.',
  },
  {
    name: 'goss guest BVT, GCP live',
    catalog: 'specs/goss/gcp-postgres.yaml · gcp-include.yaml',
    scope: `Five guest baseline checks: OS release, package consistency, failed services, NTP enabled, and clock synchronized. Also covers DB dependency and all 15 goss resource types. Recorded sample: ${liveSample.goss_checks.length} checks.`,
    role: 'Real guest Pre-QA on a Debian VM from the CLI. Baseline checks run after bootstrap and leave image and time settings unchanged. Tempest is skipped on this path.',
  },
  {
    name: 'Failure-mode suite',
    catalog: 'eight mock scenarios',
    scope: 'ok, provision-fail, connect-fail, slow, quota, iaas-missing, goss-fail, tempest-fail.',
    role: 'Negative BVT. Each id names the expected stop, the failing check, and whether cleanup still runs.',
  },
]

const CRITERIA = [
  ['Entry', 'Pre-QA starts with the Tempest lane, then DBaaS lifecycle, then goss, then cleanup.'],
  ['Lane independence', 'Tempest and goss report separately. A control-plane pass can still fail on the guest.'],
  ['Named oracle', 'A fail names the check: identity.issue_token, pg_isready, or mysqladmin ping.'],
  ['Guest gate', 'goss runs after DBaaS is STABLE and the dependent VM is found.'],
  ['Guest baseline', 'GCP live: OS release identifies the system, every package is in a consistent state, no systemd unit has failed, NTP is enabled, and the clock is synchronized.'],
  ['Handover', 'Proposed gate: both Tempest and goss pass, and cleanup succeeds. A failed check returns the build to the provider. A skipped lane leaves that part of the handover unverified.'],
  ['Cleanup', 'Cleanup still runs after a failed cycle.'],
  ['Honesty', 'Mock results are labeled mock-simulated. Live goss evidence is CLI-only and appears here as a recorded sample.'],
  ['Harness gate', 'Default CI fails when mock coverage of src/guard and src/mock_server drops below 80%.'],
]

const STANDARDS = [
  {
    ref: 'ISO/IEC 25010',
    use: 'Quality characteristics used to sort the BVT, not a certification claim.',
    mapping: 'Functional suitability: API smoke and DB ready/query. Reliability: image consistency, NTP synchronization, STABLE wait, and cleanup after fail. Compatibility: VM matched to the DBaaS instance.',
  },
  {
    ref: 'ISO/IEC/IEEE 29119',
    use: 'Test-documentation habits: item, entry, suite, pass/fail, suspension.',
    mapping: 'Entry is the six-step rail. Suites are the catalogs above. tempest-fail suspends goss. Exit is a named pass or fail.',
  },
  {
    ref: 'IEEE 829 (legacy)',
    use: 'Legacy test-documentation practice, since replaced by ISO/IEC/IEEE 29119: each suite keeps an identifier, expected result, and evidence.',
    mapping: 'Scenario ids, catalog check ids, rail actuals, and the recorded live goss dump.',
  },
  {
    ref: 'RFC 5905 (NTPv4)',
    use: 'Technical reference for network time synchronization.',
    mapping: 'GCP live checks that NTP is enabled and that the guest reports a synchronized clock. It does not measure clock offset against a threshold.',
  },
  {
    ref: 'BVT practice',
    use: 'Minimum build verification before deeper Server QA.',
    mapping: 'This harness is the Pre-QA gate. Full Server QA stays outside this release.',
  },
]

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
    name: 'GCP live',
    where: 'CLI --mode live --target gcp',
    what: 'Existing IaaS VM with localhost PostgreSQL. Real goss over SSH for every resource type. serve stays on localhost. Tempest is skipped. Cleanup leaves the VM running.',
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
  'Docker live and GCP live are the paths that run the real goss binary over SSH, from the CLI.',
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
  'Image and NTP baseline checks run only on GCP live Debian guests. Mock and Docker guest suites cover DB dependency and SSH harness checks. The baseline does not verify an image signature or measure clock offset.',
  'Worker TypeScript lifecycle and scenario handling have no automated behavior tests.',
  'The Next.js UI has no browser e2e suite. Frontend CI stops at type-check, lint, and build.',
  'Live Tempest is preflight only. No job executes the Tempest suite against OpenStack.',
  'tests/live sits outside default CI. Docker live depends on the optional workflow or a local daemon. GCP live depends on operator SSH settings.',
  'Mock Tempest keys off the scenario. POST /api/tempest/validate does not call the catalog HTTP paths.',
  'quality.json is a checked-in collect-only inventory. It is not a live CI badge.',
]

export default function QualityPage() {
  return (
    <div className="container-wide space-y-4 py-6">
      <section className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="eyebrow">§ Quality</p>
          <h1 className="mt-1 text-3xl md:text-4xl">Server Pre-QA strategy</h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-fg-secondary">
            This page is the QAE view of the harness. Tempest and goss were chosen so IaaS and DBaaS builds can go through
            BVT before Server QA. The pytest inventory later on this page checks the harness itself. The recorded GCP live
            goss sample is also on this page.
          </p>
          <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-sm">
            <a href="#problem-heading" className="link">
              Problem
            </a>
            <a href="#suites-heading" className="link">
              Suites
            </a>
            <a href="#criteria-heading" className="link">
              Pass criteria
            </a>
            <a href="#standards-heading" className="link">
              Quality rules
            </a>
            <a href="#live-sample-heading" className="link">
              Live sample
            </a>
            <a href="#gaps-heading" className="link">
              Gaps
            </a>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <span className="badge-neutral">Pre-QA / BVT</span>
          <span className="badge-neutral">{quality.totalTests} harness tests</span>
        </div>
      </section>

      <section className="panel" aria-labelledby="problem-heading">
        <div className="panel-header">
          <h2 id="problem-heading" className="scroll-mt-24 text-lg">
            Problem and hypothesis
          </h2>
        </div>
        <div className="space-y-3 p-4 text-sm leading-6 text-fg-secondary">
          <p>
            Server QA often starts after a build is already handed over. If the image is broken, or a baseline guest
            service such as time sync is unset, the main Server QA pass becomes the bottleneck. The same intake problem
            appears when the IaaS control plane looks healthy and the dependent VM still cannot use DBaaS.
          </p>
          <p>
            Hypothesis: if control-plane BVT and guest BVT run as separate lanes before Server QA, a broken intake build
            fails early with a named check, and cleanup still runs.
          </p>
          <p>
            Evidence in this release is the named mock failures, the six-step rail, and the recorded GCP live goss sample,
            which includes image consistency and NTP checks. The reduction in blocked Server QA time has not been
            measured; proposed metrics are the share of intake builds rejected by Pre-QA and the share of defective
            builds that still reach Server QA.
          </p>
        </div>
      </section>

      <section className="panel overflow-hidden" aria-labelledby="suites-heading">
        <div className="panel-header">
          <h2 id="suites-heading" className="scroll-mt-24 text-lg">
            Suites
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table quality-table" role="table">
            <caption className="sr-only">Pre-QA suites, catalogs, and the job of each suite</caption>
            <thead role="rowgroup">
              <tr role="row">
                <th role="columnheader" scope="col" className="whitespace-nowrap">
                  suite
                </th>
                <th role="columnheader" scope="col" className="whitespace-nowrap">
                  catalog
                </th>
                <th role="columnheader" scope="col">what this release pins</th>
                <th role="columnheader" scope="col">Pre-QA job</th>
              </tr>
            </thead>
            <tbody role="rowgroup">
              {SUITES.map((suite) => (
                <tr role="row" key={suite.name}>
                  <th role="rowheader" scope="row">{suite.name}</th>
                  <td role="cell" data-label="catalog" className="font-mono text-[13px]">{suite.catalog}</td>
                  <td role="cell" data-label="what this release pins">{suite.scope}</td>
                  <td role="cell" data-label="Pre-QA job">{suite.role}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="border-t border-line px-4 py-3 text-sm text-fg-secondary">
          Image and NTP baseline checks are part of the GCP live guest suite. The mock and Docker suites verify the DB
          dependency and SSH access.
        </p>
      </section>

      <section className="panel overflow-hidden" aria-labelledby="criteria-heading">
        <div className="panel-header">
          <h2 id="criteria-heading" className="scroll-mt-24 text-lg">
            Pass criteria
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table quality-table" role="table">
            <caption className="sr-only">Pre-QA pass criteria</caption>
            <thead role="rowgroup">
              <tr role="row">
                <th role="columnheader" scope="col" className="whitespace-nowrap">
                  rule
                </th>
                <th role="columnheader" scope="col">criterion</th>
              </tr>
            </thead>
            <tbody role="rowgroup">
              {CRITERIA.map(([rule, criterion]) => (
                <tr role="row" key={rule}>
                  <th role="rowheader" scope="row">{rule}</th>
                  <td role="cell" data-label="criterion">{criterion}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel overflow-hidden" aria-labelledby="standards-heading">
        <div className="panel-header">
          <h2 id="standards-heading" className="scroll-mt-24 text-lg">
            Referenced quality rules
          </h2>
          <span className="badge-neutral">reference, not certification</span>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table quality-table" role="table">
            <caption className="sr-only">Quality standards and practices referenced by this strategy</caption>
            <thead role="rowgroup">
              <tr role="row">
                <th role="columnheader" scope="col" className="whitespace-nowrap">
                  reference
                </th>
                <th role="columnheader" scope="col" className="whitespace-nowrap">
                  how it is used
                </th>
                <th role="columnheader" scope="col">mapping in this harness</th>
              </tr>
            </thead>
            <tbody role="rowgroup">
              {STANDARDS.map((row) => (
                <tr role="row" key={row.ref}>
                  <th role="rowheader" scope="row">{row.ref}</th>
                  <td role="cell" data-label="how it is used">{row.use}</td>
                  <td role="cell" data-label="mapping in this harness">{row.mapping}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="border-t border-line px-4 py-3 text-sm text-fg-secondary">
          These references explain the quality language. They do not claim ISO or IEEE certification. Implementation
          detail for oracles and mock versus live stays on the{' '}
          <Link href="/docs" className="link">
            Docs
          </Link>{' '}
          page.
        </p>
      </section>

      <LiveGossSample />

      <section className="panel" aria-labelledby="gaps-heading">
        <div className="panel-header">
          <h2 id="gaps-heading" className="scroll-mt-24 text-lg">
            Known gaps
          </h2>
        </div>
        <ul className="list-disc space-y-2 px-8 py-4 text-sm text-fg-secondary">
          {GAPS.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>

      <section>
        <div className="mb-3">
          <h2 className="text-lg">Harness inventory</h2>
          <p className="mt-1 max-w-3xl text-sm text-fg-secondary">
            Counts come from the checked-in inventory file, collected with pytest --collect-only. This block verifies the
            harness. It is separate from the Server Pre-QA suites above.
          </p>
        </div>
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
      </section>

      <section className="panel" aria-labelledby="strategy-heading">
        <div className="panel-header">
          <h2 id="strategy-heading" className="text-lg">
            Harness test strategy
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
            Docker live and GCP live are the paths that execute real goss.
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
          <table className="data-table quality-table" role="table">
            <caption className="sr-only">What CI runs compared with the checked-in inventory</caption>
            <thead role="rowgroup">
              <tr role="row">
                <th role="columnheader" scope="col">workflow</th>
                <th role="columnheader" scope="col">runs</th>
                <th role="columnheader" scope="col">outside this gate</th>
              </tr>
            </thead>
            <tbody role="rowgroup">
              {CI_ROWS.map((row) => (
                <tr role="row" key={row.name}>
                  <th role="rowheader" scope="row" className="font-mono text-[13px]">
                    {row.name}
                  </th>
                  <td role="cell" data-label="runs">{row.runs}</td>
                  <td role="cell" data-label="outside this gate">{row.skips}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="border-t border-line px-4 py-2 text-[11px] text-fg-muted">
          Inventory counts collected cases. They do not report the latest workflow conclusion. generatedAt{' '}
          {quality.generatedAt}. commit {quality.commit}.
        </p>
      </section>

      <section className="panel overflow-hidden" aria-labelledby="modes-heading">
        <div className="panel-header">
          <h2 id="modes-heading" className="text-lg">
            Mock vs live paths
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="data-table quality-table" role="table">
            <caption className="sr-only">Execution modes and what each one actually runs</caption>
            <thead role="rowgroup">
              <tr role="row">
                <th role="columnheader" scope="col">mode</th>
                <th role="columnheader" scope="col">where it runs</th>
                <th role="columnheader" scope="col">what it guarantees</th>
              </tr>
            </thead>
            <tbody role="rowgroup">
              {MODES.map((mode) => (
                <tr role="row" key={mode.name}>
                  <th role="rowheader" scope="row">{mode.name}</th>
                  <td role="cell" data-label="where it runs">{mode.where}</td>
                  <td role="cell" data-label="what it guarantees">{mode.what}</td>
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

    </div>
  )
}
