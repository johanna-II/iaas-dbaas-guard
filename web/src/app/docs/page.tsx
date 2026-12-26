export default function DocsPage() {
  return (
    <div className="container-prose space-y-4 py-6">
      <section>
        <p className="eyebrow">§ Docs</p>
        <h1 className="mt-1 text-3xl md:text-4xl">How the harness works</h1>
        <p className="mt-2 text-sm text-fg-secondary">
          Mock mode is the default. Docker live stays on the CLI.
        </p>
      </section>
      <div className="panel">
        <div className="panel-header">
          <h2 className="text-lg">Names and modes</h2>
        </div>
        <div className="space-y-3 p-4 text-sm leading-6">
          <p>
            <strong>dbaas</strong> is the database service. <strong>goss</strong> is the server-validation tool that
            checks the VM can reach that database.
          </p>
          <p>
            Mock mode is the default. Docker live brings up an sshd VM plus PostgreSQL and MySQL, then runs the real goss
            binary over SSH and always tears the stand-in down.
          </p>
          <p>OCI live is deferred. This release does not create cloud accounts or resources.</p>
          <pre className="code-block">{`python -m guard run --mode mock
python -m guard run --mode live --target docker --engine mysql-public`}</pre>
        </div>
      </div>
    </div>
  )
}
