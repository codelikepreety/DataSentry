// In development the Vite proxy handles /api. When hosted, VITE_API_URL points at the backend.
const BASE = (import.meta.env.VITE_API_URL || "").replace(/\/+$/, "") + "/api";

// The password is kept for this browser tab only and sent as a header, never in a URL.
const KEY = "datasentry.password";
let password = sessionStorage.getItem(KEY) || "";

export function setPassword(value) {
  password = value;
  if (value) sessionStorage.setItem(KEY, value);
  else sessionStorage.removeItem(KEY);
}

async function call(path, options = {}) {
  const headers = { ...options.headers };
  if (password) headers.Authorization = `Bearer ${password}`;
  let res;
  try {
    res = await fetch(BASE + path, { ...options, headers });
  } catch {
    throw new Error("Cannot reach the server. It may be starting up; try again in a minute.");
  }
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const detail = body?.detail;
    const error = new Error(typeof detail === "string" ? detail : `Request failed (${res.status})`);
    error.status = res.status;
    throw error;
  }
  return res;
}

const request = async (path, options) => (await call(path, options)).json();

const post = (path, data) =>
  request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: data ? JSON.stringify(data) : undefined,
  });

const query = (target) => (target ? `?target=${encodeURIComponent(target)}` : "");

// Files are fetched with the password header and then saved, since a plain link cannot send it.
async function save(path, fallbackName) {
  const res = await call(path);
  const name = /filename="([^"]+)"/.exec(res.headers.get("Content-Disposition") || "")?.[1];
  const url = URL.createObjectURL(await res.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = name || fallbackName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export const api = {
  auth: () => request("/auth"),
  upload(file) {
    const form = new FormData();
    form.append("file", file);
    return request("/datasets", { method: "POST", body: form });
  },
  analysis: (id, target) => request(`/datasets/${id}/analysis${query(target)}`),
  runAction: (id, action, feature) => post(`/datasets/${id}/actions`, { action, feature }),
  undo: (id) => post(`/datasets/${id}/undo`),
  rollback: (id, version) => post(`/datasets/${id}/rollback`, { version }),
  downloadCsv: (id, version) =>
    save(`/datasets/${id}/download${version == null ? "" : `?version=${version}`}`, "dataset.csv"),
  downloadReport: (id, kind, target) =>
    save(`/datasets/${id}/report.${kind}${query(target)}`, `report.${kind}`),
};

export const ACTION_LABELS = {
  drop_feature: "Drop feature",
  median_impute: "Fill missing with median",
  mean_impute: "Fill missing with mean",
  mode_impute: "Fill missing with most common value",
  drop_missing_rows: "Drop rows where missing",
  log_transform: "Log transform",
  clip_outliers: "Clip outliers",
  standard_scale: "Standard scale",
  drop_duplicates: "Drop duplicate rows",
};
