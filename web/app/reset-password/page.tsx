"use client";

import Link from "next/link";
import { FormEvent, Suspense, useState } from "react";
import { useSearchParams } from "next/navigation";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function ResetPasswordForm() {
  const params = useSearchParams();
  const token = params.get("token");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setError("");
    const data = new FormData(event.currentTarget);
    const password = String(data.get("password") ?? "");
    const confirm = String(data.get("confirm") ?? "");
    if (password !== confirm) { setError("Passwords do not match."); return; }
    setBusy(true);
    try {
      const response = await fetch(`${API}/api/v1/auth/reset-password`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, new_password: password }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail ?? "Password reset failed");
      setMessage("Your password has been updated. Sign in with your new password.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Password reset failed");
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel narrow"><p className="eyebrow">ACCOUNT RECOVERY</p><h1>Choose a new password</h1>
    {!token && <p className="error">This reset link is missing its token.</p>}
    <form className="form" onSubmit={submit}>
      <label>New password<input name="password" type="password" minLength={12} maxLength={128} required autoComplete="new-password" /></label>
      <label>Confirm password<input name="confirm" type="password" minLength={12} maxLength={128} required autoComplete="new-password" /></label>
      {error && <p className="error">{error}</p>}{message && <p className="success">{message}</p>}
      <button disabled={busy || !token || Boolean(message)}>{busy ? "Updating…" : "Update password"}</button>
    </form>
    <p className="muted"><Link href="/login">Back to sign in</Link></p>
  </section>;
}

export default function ResetPasswordPage() {
  return <Suspense fallback={<section className="panel narrow"><h1>Reset password</h1><p>Loading reset link…</p></section>}><ResetPasswordForm /></Suspense>;
}
