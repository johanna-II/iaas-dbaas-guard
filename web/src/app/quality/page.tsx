import quality from '../../../public/quality.json'

export default function QualityPage() {
  return (
    <div className="container-wide space-y-4 py-6">
      <p className="eyebrow">Quality</p>
      <h1 className="text-3xl">Test inventory</h1>
      <p className="text-sm text-fg-secondary">
        Snapshot generated for the first release. CI remains the source of truth.
      </p>
      <div className="grid gap-3 md:grid-cols-3">
        <div className="panel p-4">
          <p className="eyebrow">total</p>
          <p className="mt-2 font-mono text-3xl">{quality.totalTests}</p>
        </div>
        {quality.layers.map((layer) => (
          <div key={layer.key} className="panel p-4">
            <p className="eyebrow">{layer.label}</p>
            <p className="mt-2 font-mono text-3xl">{layer.count}</p>
            <p className="mt-1 text-xs text-fg-muted">{layer.path}</p>
          </div>
        ))}
      </div>
    </div>
  )
}
