'use client'

import type { HistoryEntry } from '@/lib/history'
import { statusClass } from '@/lib/status'

export default function RunHistory({
  entries,
  onSelect,
}: {
  entries: HistoryEntry[]
  onSelect: (entry: HistoryEntry) => void
}) {
  return (
    <section className="panel overflow-hidden" aria-labelledby="history-heading">
      <div className="panel-header">
        <h2 id="history-heading" className="text-lg">
          Run history
        </h2>
        <span className="badge-neutral">{entries.length} stored</span>
      </div>
      {entries.length === 0 ? (
        <p className="px-4 py-6 text-sm text-fg-secondary">No runs in this browser yet. Refresh keeps the last evidence after a cycle.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="data-table">
            <caption className="sr-only">Recent mock cycles stored in this browser</caption>
            <thead>
              <tr>
                <th scope="col">runId</th>
                <th scope="col">scenario</th>
                <th scope="col">engine</th>
                <th scope="col">Tempest</th>
                <th scope="col">goss</th>
                <th scope="col">result</th>
                <th scope="col">action</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.runId}>
                  <td className="font-mono text-[12px]">{entry.runId}</td>
                  <td className="font-mono text-[13px]">{entry.scenario}</td>
                  <td className="font-mono text-[13px]">{entry.engine}</td>
                  <td>
                    <span className={statusClass(entry.tempestStatus)}>{entry.tempestStatus}</span>
                  </td>
                  <td>
                    <span className={statusClass(entry.gossStatus)}>{entry.gossStatus}</span>
                  </td>
                  <td>
                    <span className={statusClass(entry.ok ? 'pass' : 'fail')}>{entry.ok ? 'pass' : 'fail'}</span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn-secondary btn-sm"
                      onClick={() => onSelect(entry)}
                      aria-label={`Show evidence for run ${entry.runId}`}
                    >
                      Show run {entry.scenario}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
