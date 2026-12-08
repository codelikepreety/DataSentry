const BASE = "/api";

async function request(path, options) {
  let res;
  try {
    res = await fetch(BASE + path, options);
  } catch {
    throw new Error("Cannot reach the server. Is the backend running?");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    const detail = body?.detail;
    const error = new Error(typeof detail === "string" ? detail : `Request failed (${res.status})`);
    error.status = res.status;
    throw error;
  }
  return body;
}

const post = (path, data) =>
  request(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: data ? JSON.stringify(data) : undefined,
  });

const query = (target) => (target ? `?target=${encodeURIComponent(target)}` : "");

export const api = {
  upload(file) {
    const form = new FormData();
    form.append("file", file);
    return request("/datasets", { method: "POST", body: form });
  },
  analysis: (id, target) => request(`/datasets/${id}/analysis${query(target)}`),
  runAction: (id, action, feature) => post(`/datasets/${id}/actions`, { action, feature }),
  undo: (id) => post(`/datasets/${id}/undo`),
  rollback: (id, version) => post(`/datasets/${id}/rollback`, { version }),
  downloadUrl: (id, version) =>
    `${BASE}/datasets/${id}/download${version == null ? "" : `?version=${version}`}`,
  reportUrl: (id, kind, target) => `${BASE}/datasets/${id}/report.${kind}${query(target)}`,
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
