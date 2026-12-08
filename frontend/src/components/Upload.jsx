import { useRef, useState } from "react";

const icon = (path) => (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {path}
  </svg>
);

const POINTS = [
  {
    title: "Score it",
    text: "One 0–100 quality score, with the points lost to missing values, duplicates, skew and outliers.",
    icon: icon(<><path d="M12 21a9 9 0 1 1 9-9" /><path d="M12 12l4-4" /><circle cx="12" cy="12" r="1" /></>),
  },
  {
    title: "Spot risky features",
    text: "Finds ID-like columns, target leakage and features that duplicate each other.",
    icon: icon(<><circle cx="11" cy="11" r="7" /><path d="M21 21l-4.3-4.3" /><path d="M11 8v3" /><path d="M11 14h.01" /></>),
  },
  {
    title: "Fix and undo",
    text: "Apply a fix in one click. Every change is a version you can undo or restore.",
    icon: icon(<><path d="M3 12a9 9 0 1 0 3-6.7" /><path d="M3 4v5h5" /><path d="M9 12l2 2 4-4" /></>),
  },
];

export default function Upload({ busy, onUpload }) {
  const input = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [problem, setProblem] = useState("");

  function take(file) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setProblem("Please choose a .csv file.");
      return;
    }
    setProblem("");
    onUpload(file);
  }

  async function trySample() {
    setProblem("");
    try {
      const res = await fetch("/sample.csv");
      if (!res.ok) throw new Error();
      take(new File([await res.blob()], "sample-customers.csv", { type: "text/csv" }));
    } catch {
      setProblem("Could not load the sample data.");
    }
  }

  return (
    <>
      <section
        className={`card drop ${dragging ? "dragging" : ""}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragging(true);
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragging(false);
          take(e.dataTransfer.files[0]);
        }}
      >
        <div className="drop-icon">
          {icon(<><path d="M12 16V4" /><path d="M7 9l5-5 5 5" /><path d="M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" /></>)}
        </div>
        <h2>Drop your CSV here</h2>
        <p className="muted">or pick a file from your computer. Up to 50 MB.</p>
        <input ref={input} type="file" accept=".csv" hidden onChange={(e) => take(e.target.files[0])} />
        <div className="drop-actions">
          <button className="primary" disabled={busy} onClick={() => input.current.click()}>
            {busy ? "Uploading…" : "Choose CSV"}
          </button>
          <button disabled={busy} onClick={trySample}>
            Try sample data
          </button>
        </div>
        {problem && <p className="problem">{problem}</p>}
      </section>

      <div className="points">
        {POINTS.map((p) => (
          <div className="point" key={p.title}>
            <div className="point-icon">{p.icon}</div>
            <h3>{p.title}</h3>
            <p>{p.text}</p>
          </div>
        ))}
      </div>
    </>
  );
}
