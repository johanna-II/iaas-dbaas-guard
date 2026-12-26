export default function DocsPage() {
  return (
    <div className="container-wide space-y-4 py-6">
      <p className="eyebrow">Docs</p>
      <h1 className="text-3xl">How the harness works</h1>
      <div className="panel space-y-3 p-4 text-sm leading-6">
        <p>
          <strong>dbaas</strong> is the database service. <strong>goss</strong> is the server-validation tool that
          checks the VM can reach that database.
        </p>
        <p>Mock mode is the default. Docker live brings up an sshd VM plus PostgreSQL and MySQL, then runs the real goss binary over SSH and always tears the stand-in down.</p>
        <p>OCI live is deferred. This release does not create cloud accounts or resources.</p>
        <pre className="code-block">{`python -m guard run --mode mock
python -m guard run --mode live --target docker --engine mysql-public`}</pre>
      </div>
    </div>
  )
}
