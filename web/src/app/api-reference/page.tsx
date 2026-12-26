export default function ApiReferencePage() {
  return (
    <div className="container-prose space-y-4 py-6">
      <section>
        <p className="eyebrow">§ API</p>
        <h1 className="mt-1 text-3xl md:text-4xl">Mock OpenAPI</h1>
        <p className="mt-2 text-sm text-fg-secondary">
          The published spec is served at{' '}
          <a className="link" href="/openapi.yaml">
            /openapi.yaml
          </a>
          . The Worker implements the same paths. This API is mock-only: SSH, the goss binary, and real Tempest stay on
          the CLI.
        </p>
      </section>
      <div className="panel">
        <div className="panel-header">
          <h2 className="text-lg">Scenario header</h2>
          <span className="font-mono text-[11px] text-fg-muted">X-Mock-Scenario</span>
        </div>
        <div className="space-y-3 p-4 text-sm leading-6 text-fg-secondary">
          <p>
            Send <span className="font-mono text-[13px]">X-Mock-Scenario</span> on mock requests, or pass{' '}
            <span className="font-mono text-[13px]">scenario</span> in the JSON body of{' '}
            <span className="font-mono text-[13px]">POST /api/runs</span>. Unknown values fall back to{' '}
            <span className="font-mono text-[13px]">ok</span>.
          </p>
          <p>
            Values: <span className="font-mono text-[13px]">ok</span>,{' '}
            <span className="font-mono text-[13px]">provision-fail</span>,{' '}
            <span className="font-mono text-[13px]">connect-fail</span>,{' '}
            <span className="font-mono text-[13px]">slow</span>, <span className="font-mono text-[13px]">quota</span>,{' '}
            <span className="font-mono text-[13px]">iaas-missing</span>,{' '}
            <span className="font-mono text-[13px]">goss-fail</span>,{' '}
            <span className="font-mono text-[13px]">tempest-fail</span>.
          </p>
        </div>
      </div>
      <div className="panel">
        <div className="panel-header">
          <h2 className="text-lg">Simulated flags</h2>
        </div>
        <div className="space-y-3 p-4 text-sm leading-6 text-fg-secondary">
          <p>
            Mock Tempest and mock goss payloads set <span className="font-mono text-[13px]">simulated: true</span>. Tempest
            results also set <span className="font-mono text-[13px]">cloud: false</span> and{' '}
            <span className="font-mono text-[13px]">mode: mock-simulated</span>. Goss results set{' '}
            <span className="font-mono text-[13px]">ssh: false</span>. Lane objects on a run expose the same simulated
            flag.
          </p>
          <p>
            Mock Tempest loads the catalog and keys off the scenario. It does not call{' '}
            <span className="font-mono text-[13px]">POST /api/identity/tokens</span>. That identity endpoint still exists
            as a standalone mock: <span className="font-mono text-[13px]">tempest-fail</span> returns HTTP 401 there.
          </p>
        </div>
      </div>
      <div className="panel">
        <div className="panel-header">
          <h2 className="text-lg">Paths</h2>
          <span className="font-mono text-[11px] text-fg-muted">mock worker</span>
        </div>
        <pre className="code-block m-4">{`GET  /health
GET  /api/engines
GET  /api/scenarios
POST /api/dbaas/instances
GET  /api/dbaas/instances/{instanceId}/metadata
GET  /api/iaas/instances
GET  /api/tempest/catalog
POST /api/tempest/validate
POST /api/identity/tokens
GET  /api/network
POST /api/goss/validate
POST /api/runs`}</pre>
        <p className="px-4 pb-4 text-sm text-fg-secondary">
          <span className="font-mono text-[13px]">POST /api/runs</span> executes one mock cycle of the six-step Tempest
          rail: tempest-api, create-dbaas, wait-stable, find-vm, goss-validate, cleanup.
        </p>
      </div>
    </div>
  )
}
