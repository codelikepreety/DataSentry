import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "./api.js";
import Upload from "./components/Upload.jsx";
import ScoreCard from "./components/ScoreCard.jsx";
import Recommendations from "./components/Recommendations.jsx";
import FeatureTable from "./components/FeatureTable.jsx";
import History from "./components/History.jsx";

const SAVED = "datasentry.session";

function loadSaved() {
  try {
    return JSON.parse(localStorage.getItem(SAVED)) || {};
  } catch {
    return {};
  }
}

export default function App() {
  const saved = useRef(loadSaved()).current;
  const [datasetId, setDatasetId] = useState(saved.datasetId || null);
  const [target, setTarget] = useState(saved.target || "");
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const refresh = useCallback(async (id, tgt) => {
    try {
      setData(await api.analysis(id, tgt));
    } catch (e) {
      if (e.status === 404) reset();
      else setError(e.message);
    }
  }, []);

  useEffect(() => {
    if (datasetId) refresh(datasetId, target);
  }, [datasetId, target, refresh]);

  useEffect(() => {
    localStorage.setItem(SAVED, JSON.stringify({ datasetId, target }));
  }, [datasetId, target]);

  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(""), 4000);
    return () => clearTimeout(timer);
  }, [notice]);

  function reset() {
    setDatasetId(null);
    setTarget("");
    setData(null);
  }

  // Runs a change on the server, then reloads the analysis.
  async function run(task) {
    setBusy(true);
    setError("");
    try {
      const result = await task();
      setNotice(result.description || "Done");
      await refresh(datasetId, target);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function handleUpload(file) {
    setBusy(true);
    setError("");
    try {
      const result = await api.upload(file);
      setData(null);
      setTarget("");
      setDatasetId(result.dataset_id);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <header className="top">
        <div>
          <h1>DataSentry</h1>
          <p>Check a CSV before you train on it: score it, find risky features, fix them, undo anything.</p>
        </div>
        {data && (
          <button className="ghost" onClick={reset}>
            New dataset
          </button>
        )}
      </header>

      {error && (
        <div className="banner error" role="alert">
          {error}
          <button className="link" onClick={() => setError("")}>
            Dismiss
          </button>
        </div>
      )}

      {!datasetId && <Upload busy={busy} onUpload={handleUpload} />}
      {datasetId && !data && !error && <p className="muted">Analysing…</p>}

      {data && (
        <>
          <ScoreCard data={data} target={target} onTarget={setTarget} />
          <Recommendations
            items={data.analysis.recommendations}
            busy={busy}
            onApply={(action, feature) => run(() => api.runAction(datasetId, action, feature))}
          />
          <FeatureTable features={data.analysis.features} hasTarget={!!data.analysis.target} />
          <History
            data={data}
            target={target}
            busy={busy}
            onUndo={() => run(async () => ({ description: `Undid: ${(await api.undo(datasetId)).description}` }))}
            onRollback={(version) => run(() => api.rollback(datasetId, version))}
          />
        </>
      )}

      {notice && <div className="toast">{notice}</div>}
    </div>
  );
}
