"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function RegisterPage() {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setError("");
    setBusy(true);
    const form = event.currentTarget;
    const data = new FormData(form);
    try {
      const response = await fetch(`${API}/api/v1/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: data.get("email"), password: data.get("password") }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail ?? "Unable to create account");
      setMessage("Account created. Check your email for the verification link before signing in.");
      form.reset();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to create account");
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel narrow"><p className="eyebrow">GET STARTED</p><h1>Create your account</h1><p className="muted">A personal workspace, running on your own terms.</p>
    <form onSubmit={submit} className="form">
      <label>Email<input name="email" type="email" required autoComplete="email" /></label>
      <label>Password<input name="password" type="password" minLength={12} required autoComplete="new-password" /><small>Use at least 12 characters.</small></label>
      {error && <p className="error">{error}</p>}
      {message && <p className="success">{message}</p>}
      <button disabled={busy}>{busy ? "Creating…" : "Create account"}</button>
    </form>
    <p className="muted">Already registered? <Link href="/login">Sign in</Link></p>
  </section>;
}
