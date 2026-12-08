export default function History({ data, busy, onUndo, onRollback, onCsv, onReport }) {
  const versions = [...data.history].reverse();

  return (
    <section className="card">
      <div className="card-head">
        <h2>History and downloads</h2>
        <div className="filters">
          <button disabled={busy} onClick={() => onCsv()}>
            Cleaned CSV
          </button>
          <button disabled={busy} onClick={() => onReport("pdf")}>
            PDF report
          </button>
          <button disabled={busy} onClick={() => onReport("json")}>
            JSON report
          </button>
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
                <button className="link" disabled={busy} onClick={() => onCsv(v.version)}>
                  CSV
                </button>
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
