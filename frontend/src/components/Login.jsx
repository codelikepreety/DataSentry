import { useState } from "react";

export default function Login({ busy, wrong, onSubmit }) {
  const [value, setValue] = useState("");

  return (
    <section className="card login">
      <h2>Password required</h2>
      <p className="muted">This DataSentry is private.</p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (value) onSubmit(value);
        }}
      >
        <input
          type="password"
          value={value}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Password"
          aria-label="Password"
          autoComplete="current-password"
          autoFocus
        />
        <button className="primary" disabled={busy || !value}>
          {busy ? "Checking…" : "Enter"}
        </button>
      </form>
      {wrong && <p className="problem">That password is not right.</p>}
    </section>
  );
}
