import { api } from "../api.js";

export default function History({ data, target, busy, onUndo, onRollback }) {
  const id = data.dataset_id;
  const versions = [...data.history].reverse();

  return (
    <section className="card">
      <div className="card-head">
        <h2>History and downloads</h2>
        <div className="filters">
          <a className="button" href={api.downloadUrl(id)}>
            Cleaned CSV
          </a>
          <a className="button" href={api.reportUrl(id, "pdf", target)}>
            PDF report
          </a>
          <a className="button" href={api.reportUrl(id, "json", target)}>
            JSON report
          </a>
        </div>
      </div>
      <ul className="history">
        {versions.map((v, i) => (
          <li key={v.version}>
            <span className="ver">v{v.version}</span>
            <span className="grow">
              {v.description}
              <span className="muted small">
                {" "}
                · {v.rows.toLocaleString()} rows, {v.columns} columns
              </span>
            </span>
            {i === 0 ? (
              <>
                <span className="chip good">Current</span>
                {v.version !== 0 && (
                  <button className="ghost" disabled={busy} onClick={onUndo}>
                    Undo
                  </button>
                )}
              </>
            ) : (
              <>
                <a className="link" href={api.downloadUrl(id, v.version)}>
                  CSV
                </a>
                <button className="ghost" disabled={busy} onClick={() => onRollback(v.version)}>
                  Restore
                </button>
              </>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}
