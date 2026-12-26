import quality from '../../../public/quality.json'

export default function QualityPage() {
  return (
    <div className="container-wide space-y-4 py-6">
      <section className="flex flex-col gap-3 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="eyebrow">§ Quality</p>
          <h1 className="mt-1 text-3xl md:text-4xl">Test inventory</h1>
          <p className="mt-2 max-w-2xl text-sm text-fg-secondary">
            Snapshot generated for the first release. CI remains the source of truth.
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
    </div>
  )
}
