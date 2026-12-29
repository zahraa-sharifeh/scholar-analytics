"use client";

import { useState } from "react";
import { api, type AuthStatus } from "@/lib/api";

export function OwnerAccessBar({
  status,
  onChange,
}: {
  status: AuthStatus | null;
  onChange: (next: AuthStatus) => void;
}) {
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (!status) return null;

  async function unlock(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const next = await api.unlock(password);
      setPassword("");
      onChange(next);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not unlock.");
    } finally {
      setBusy(false);
    }
  }

  async function lock() {
    setBusy(true);
    setError("");
    try {
      onChange(await api.lock());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not lock.");
    } finally {
      setBusy(false);
    }
  }

  if (!status.configured) {
    return (
      <div className="panel owner-bar" role="status">
        <p className="muted owner-bar-copy">
          Public read-only view — set <code>ADMIN_PASSWORD</code> in App Secrets to unlock importing, refreshing, and
          deleting authors.
        </p>
      </div>
    );
  }

  if (status.unlocked) {
    return (
      <div className="panel owner-bar owner-bar-unlocked" role="status">
        <p className="owner-bar-copy">
          <strong>Library editing unlocked.</strong> You can import, refresh, and delete authors in the shared library.
        </p>
        <button type="button" className="secondary" disabled={busy} onClick={lock}>
          {busy ? "Locking…" : "Lock edits"}
        </button>
      </div>
    );
  }

  return (
    <form className="panel owner-bar" onSubmit={unlock}>
      <div className="owner-bar-head">
        <label htmlFor="owner-password">Owner access</label>
        <p className="muted owner-bar-copy">
          Dashboards and CSV exports are public. Enter the admin password to import, refresh, or delete authors.
        </p>
      </div>
      <div className="search-row">
        <input
          id="owner-password"
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          placeholder="Admin password"
          autoComplete="current-password"
          required
        />
        <button type="submit" className="secondary" disabled={busy}>
          {busy ? "Unlocking…" : "Unlock edits"}
        </button>
      </div>
      {error && (
        <p className="alert alert-error owner-bar-error" role="alert">
          {error}
        </p>
      )}
    </form>
  );
}
