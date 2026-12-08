import { useState } from "react";

const LABEL_CLASS = {
  Safe: "good",
  "Needs Cleaning": "warn",
  "High Risk": "bad",
  "Leakage-Prone": "leak",
  Target: "target",
};

const show = (value, digits = 1) => (value == null ? "–" : value.toFixed(digits));
const showVif = (value) => (value == null ? "–" : value > 1000 ? "> 1000" : value.toFixed(1));

export default function FeatureTable({ features, hasTarget }) {
  const [filter, setFilter] = useState("All");
  const labels = ["All", ...Object.keys(LABEL_CLASS).filter((l) => features.some((f) => f.label === l))];
  const rows = filter === "All" ? features : features.filter((f) => f.label === filter);

  return (
    <section className="card">
      <div className="card-head">
        <h2>
          Features <span className="count">{features.length}</span>
        </h2>
        <div className="filters">
          {labels.map((l) => (
            <button key={l} className={`pill ${filter === l ? "on" : ""}`} onClick={() => setFilter(l)}>
              {l}
            </button>
          ))}
        </div>
      </div>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Feature</th>
              <th>Type</th>
              <th className="r">Missing</th>
              <th className="r">Unique</th>
              <th className="r">Skew</th>
              <th className="r">VIF</th>
              {hasTarget && <th className="r">Target corr.</th>}
              <th>Label</th>
              <th>Why</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((f) => (
              <tr key={f.name}>
                <td className="name">{f.name}</td>
                <td>{f.kind}</td>
                <td className="r">
                  <div className="miss">
                    <div className="meter">
                      <span style={{ width: `${f.missing_pct ?? 0}%` }} />
                    </div>
                    {show(f.missing_pct)}%
                  </div>
                </td>
                <td className="r">{f.unique.toLocaleString()}</td>
                <td className="r">{show(f.skew)}</td>
                <td className="r">{showVif(f.vif)}</td>
                {hasTarget && <td className="r">{show(f.target_corr, 2)}</td>}
                <td>
                  <span className={`chip ${LABEL_CLASS[f.label]}`}>{f.label}</span>
                </td>
                <td className="muted">{f.reasons.join("; ") || "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
