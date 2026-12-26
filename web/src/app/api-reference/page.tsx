export default function ApiReferencePage() {
  return (
    <div className="container-wide space-y-4 py-6">
      <p className="eyebrow">API</p>
      <h1 className="text-3xl">Mock OpenAPI</h1>
      <p className="text-sm text-fg-secondary">
        The published spec is served at <a className="underline" href="/openapi.yaml">/openapi.yaml</a>.
        The Worker implements the same paths. SSH is not part of this API.
      </p>
      <pre className="code-block">{`GET  /health
GET  /api/engines
GET  /api/scenarios
POST /api/dbaas/instances
GET  /api/dbaas/instances/{instanceId}/metadata
GET  /api/iaas/instances
POST /api/goss/validate
POST /api/runs`}</pre>
    </div>
  )
}
