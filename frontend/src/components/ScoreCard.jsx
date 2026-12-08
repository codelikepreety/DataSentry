const METRICS = [
  ["missing_ratio", "Missing cells", "missing"],
  ["duplicate_ratio", "Duplicate rows", "duplicates"],
  ["constant_ratio", "Constant columns", "constant"],
  ["skewed_ratio", "Skewed numeric columns", "skew"],
  ["outlier_ratio", "Outlier-heavy columns", "outliers"],
  ["risky_ratio", "Risky features", "risky"],
];

const TONE_LABEL = { good: "Good quality", warn: "Needs work", bad: "Poor quality" };

export function scoreTone(score) {
  return score >= 85 ? "good" : score >= 60 ? "warn" : "bad";
}

function Ring({ score }) {
  const r = 52;
  const length = 2 * Math.PI * r;
  return (
    <svg className={`ring ${scoreTone(score)}`} viewBox="0 0 120 120" role="img" aria-label={`Quality score ${score} out of 100`}>
      <circle cx="60" cy="60" r={r} className="track" />
      <circle
        cx="60"
        cy="60"
        r={r}
        className="value"
        strokeDasharray={length}
        strokeDashoffset={length * (1 - score / 100)}
        transform="rotate(-90 60 60)"
      />
      <text x="60" y="58" textAnchor="middle" className="num">
        {score}
      </text>
      <text x="60" y="76" textAnchor="middle" className="of">
        out of 100
      </text>
    </svg>
  );
}

export default function ScoreCard({ data, target, onTarget }) {
  const { analysis: a, baseline } = data;
  const change = a.quality_score - baseline.quality_score;

  return (
    <section className="card score">
      <div className="score-main">
        <Ring score={a.quality_score} />
        <div>
          <h2>
            {data.filename}
            <span className={`chip ${scoreTone(a.quality_score)}`}>{TONE_LABEL[scoreTone(a.quality_score)]}</span>
          </h2>
          <p className="muted">
            {a.rows.toLocaleString()} rows · {a.columns} columns · version v{data.version}
          </p>
          {data.version > 0 && (
            <p className={change > 0 ? "up" : change < 0 ? "down" : "muted"}>
              {change > 0 ? "+" : ""}
              {change} vs original ({baseline.quality_score})
            </p>
          )}
          <label className="field">
            Target column (optional)
            <select value={a.target || ""} onChange={(e) => onTarget(e.target.value)}>
              <option value="">None</option>
              {data.column_names.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </label>
          {target && !a.target && <p className="muted small">The chosen target is no longer in the data.</p>}
        </div>
      </div>

      <div className="tiles">
        {METRICS.map(([key, label, penalty]) => (
          <div className={`tile ${a.penalties[penalty] > 0 ? "hit" : ""}`} key={key}>
            <span className="tile-value">{(a.metrics[key] * 100).toFixed(1)}%</span>
            <span className="tile-label">{label}</span>
            <div className="meter">
              <span style={{ width: `${Math.min(100, a.metrics[key] * 100)}%` }} />
            </div>
            <span className="tile-note">
              {a.penalties[penalty] > 0 ? `−${a.penalties[penalty]} points` : "no penalty"}
            </span>
          </div>
        ))}
      </div>
    </section>
  );
}
