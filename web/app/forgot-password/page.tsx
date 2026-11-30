"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export default function ForgotPasswordPage() {
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setMessage("");
    setError("");
    setBusy(true);
    const email = new FormData(event.currentTarget).get("email");
    try {
      const response = await fetch(`${API}/api/v1/auth/request-password-reset`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail ?? "Request could not be processed");
      setMessage(result.message ?? "If an account exists, reset instructions will be sent.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Request could not be processed");
    } finally {
      setBusy(false);
    }
  }

  return <section className="panel narrow"><p className="eyebrow">ACCOUNT RECOVERY</p><h1>Reset your password</h1>
    <p className="muted">Enter the email address associated with your account. If it exists, we will send a one-time reset link.</p>
    <form className="form" onSubmit={submit}>
      <label>Email<input name="email" type="email" required autoComplete="email" /></label>
      {error && <p className="error">{error}</p>}{message && <p className="success">{message}</p>}
      <button disabled={busy}>{busy ? "Sending…" : "Send reset link"}</button>
    </form>
    <p className="muted"><Link href="/login">Back to sign in</Link></p>
  </section>;
}
