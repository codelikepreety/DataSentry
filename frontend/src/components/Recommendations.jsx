import { useState } from "react";
import { ACTION_LABELS } from "../api.js";

function Item({ rec, busy, onApply }) {
  const [action, setAction] = useState(rec.action);
  const options = [rec.action, ...rec.alternatives];

  return (
    <li className="rec">
      <div className="rec-text">
        <strong>{rec.feature ?? "Whole dataset"}</strong>
        <span className={`chip impact-${rec.impact.toLowerCase()}`}>{rec.impact} impact</span>
        <div className="muted">{rec.issue}</div>
      </div>
      <div className="rec-act">
        {options.length > 1 ? (
          <select value={action} onChange={(e) => setAction(e.target.value)} aria-label="Action">
            {options.map((o, i) => (
              <option key={o} value={o}>
                {ACTION_LABELS[o]}
                {i === 0 ? " (suggested)" : ""}
              </option>
            ))}
          </select>
        ) : (
          <span className="rec-action">{ACTION_LABELS[action]}</span>
        )}
        <button className="primary" disabled={busy} onClick={() => onApply(action, rec.feature)}>
          Apply
        </button>
      </div>
    </li>
  );
}

export default function Recommendations({ items, busy, onApply }) {
  return (
    <section className="card">
      <h2>
        Recommendations <span className="count">{items.length}</span>
      </h2>
      {items.length === 0 ? (
        <p className="done">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <circle cx="12" cy="12" r="9" />
            <path d="M8 12.5l3 3 5-6" />
          </svg>
          Nothing left to fix. The dataset is ready.
        </p>
      ) : (
        <ul className="recs">
          {items.map((rec) => (
            // The key includes the suggestion so a row resets when its advice changes.
            <Item key={`${rec.feature}|${rec.action}|${rec.issue}`} rec={rec} busy={busy} onApply={onApply} />
          ))}
        </ul>
      )}
    </section>
  );
}
