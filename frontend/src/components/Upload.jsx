import { useRef, useState } from "react";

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

  return (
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
      <h2>Upload a dataset</h2>
      <p className="muted">Drop a CSV here or pick one. Up to 50 MB.</p>
      <input ref={input} type="file" accept=".csv" hidden onChange={(e) => take(e.target.files[0])} />
      <button className="primary" disabled={busy} onClick={() => input.current.click()}>
        {busy ? "Uploading…" : "Choose CSV"}
      </button>
      {problem && <p className="problem">{problem}</p>}
    </section>
  );
}
