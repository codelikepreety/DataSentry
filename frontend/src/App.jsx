import { useCallback, useEffect, useRef, useState } from "react";
import { api, setPassword } from "./api.js";
import Login from "./components/Login.jsx";
import Upload from "./components/Upload.jsx";
import ScoreCard from "./components/ScoreCard.jsx";
import Recommendations from "./components/Recommendations.jsx";
import FeatureTable from "./components/FeatureTable.jsx";
import History from "./components/History.jsx";

// Kept per tab: a refresh keeps your dataset, a new tab starts fresh.
const SAVED = "datasentry.session";

function loadSaved() {
  try {
    return JSON.parse(sessionStorage.getItem(SAVED)) || {};
  } catch {
    return {};
  }
}

export default function App() {
  const saved = useRef(loadSaved()).current;
  const [access, setAccess] = useState("checking"); // checking | locked | open
  const [wrongPassword, setWrongPassword] = useState(false);
  const [datasetId, setDatasetId] = useState(saved.datasetId || null);
  const [target, setTarget] = useState(saved.target || "");
  const [data, setData] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // A 401 means the password is missing or was changed: go back to the password screen.
  const fail = useCallback((e) => {
    if (e.status === 401) {
      setPassword("");
      setAccess("locked");
    } else {
      setError(e.message);
    }
  }, []);

  const checkAccess = useCallback(async () => {
    try {
      const { required, ok } = await api.auth();
      setAccess(!required || ok ? "open" : "locked");
      return !required || ok;
    } catch (e) {
      setError(e.message);
      return false;
    }
  }, []);

  useEffect(() => {
    checkAccess();
  }, [checkAccess]);

  const refresh = useCallback(
    async (id, tgt) => {
      try {
        setData(await api.analysis(id, tgt));
      } catch (e) {
        if (e.status === 404) reset();
        else fail(e);
      }
    },
    [fail]
  );

  useEffect(() => {
    if (access === "open" && datasetId) refresh(datasetId, target);
  }, [access, datasetId, target, refresh]);

  useEffect(() => {
    sessionStorage.setItem(SAVED, JSON.stringify({ datasetId, target }));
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

  async function handleLogin(value) {
    setBusy(true);
    setError("");
    setPassword(value);
    const ok = await checkAccess();
    if (!ok) setPassword("");
    setWrongPassword(!ok);
    setBusy(false);
  }

  // Runs a task on the server; reloads the analysis afterwards when it changed the data.
  async function run(task, reload = true) {
    setBusy(true);
    setError("");
    try {
      const result = await task();
      if (result?.description) setNotice(result.description);
      if (reload) await refresh(datasetId, target);
    } catch (e) {
      fail(e);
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
      fail(e);
    } finally {
      setBusy(false);
    }
  }

  const open = access === "open";
  const showHero = open && !datasetId;

  return (
    <>
      <div className={`hero ${showHero ? "big" : ""}`}>
        <div className="hero-inner">
          <header className="top">
            <div className="brand">
              <svg viewBox="0 0 32 32" aria-hidden="true">
                <path d="M16 3l11 4v8c0 7-4.6 12-11 14C9.6 27 5 22 5 15V7z" fill="#fff" fillOpacity="0.16" stroke="#fff" strokeWidth="1.8" strokeLinejoin="round" />
                <path d="M11 16.5l3.5 3.5 6.5-7" fill="none" stroke="#fff" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
              DataSentry
            </div>
            {open && datasetId && (
              <button className="onhero" onClick={reset}>
                New dataset
              </button>
            )}
          </header>
          {showHero ? (
            <div className="hero-text">
              <h1>Know your data before you train on it.</h1>
              <p>Upload a CSV. Get a quality score, see which features are risky, and fix them in a click.</p>
            </div>
          ) : (
            <p className="hero-sub">Score it, find risky features, fix them, undo anything.</p>
          )}
        </div>
      </div>

      <main className="page">
      {error && (
        <div className="banner error" role="alert">
          {error}
          <button
            className="link"
            onClick={() => {
              setError("");
              if (access === "checking") checkAccess();
            }}
          >
            {access === "checking" ? "Retry" : "Dismiss"}
          </button>
        </div>
      )}

      {access === "checking" && !error && <p className="status">Connecting…</p>}
      {access === "locked" && <Login busy={busy} wrong={wrongPassword} onSubmit={handleLogin} />}
      {open && !datasetId && <Upload busy={busy} onUpload={handleUpload} />}
      {open && datasetId && !data && !error && (
        <p className="status">Analysing your data… Large files can take up to a minute.</p>
      )}

      {open && data && (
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
            busy={busy}
            onUndo={() => run(async () => ({ description: `Undid: ${(await api.undo(datasetId)).description}` }))}
            onRollback={(version) => run(() => api.rollback(datasetId, version))}
            onCsv={(version) => run(() => api.downloadCsv(datasetId, version), false)}
            onReport={(kind) => run(() => api.downloadReport(datasetId, kind, target), false)}
          />
        </>
      )}

      {notice && <div className="toast">{notice}</div>}
      </main>
      <footer className="foot">DataSentry · Uploaded files are temporary and removed when the server restarts.</footer>
    </>
  );
}
