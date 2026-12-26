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
          . The Worker implements the same paths. SSH is not part of this API.
        </p>
      </section>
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
POST /api/goss/validate
POST /api/runs`}</pre>
      </div>
    </div>
  )
}
