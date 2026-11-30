"use client";

import Link from "next/link";
import { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

function VerifyEmailContent() {
  const params = useSearchParams();
  const [message, setMessage] = useState("Verifying your email…");
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    const token = params.get("token");
    if (!token) { setMessage("Verification link is missing a token."); setFailed(true); return; }
    fetch(`${API}/api/v1/auth/verify-email`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ token }),
    }).then(async (response) => {
      const result = await response.json();
      if (!response.ok) throw new Error(result.detail ?? "Verification failed");
      setMessage("Email verified. You can now sign in.");
    }).catch((error: unknown) => {
      setMessage(error instanceof Error ? error.message : "Verification failed");
      setFailed(true);
    });
  }, [params]);
  return <section className="panel narrow"><h1>Email verification</h1><p className={failed ? "error" : "success"}>{message}</p><Link className="button" href="/login">Continue to sign in</Link></section>;
}


export default function VerifyEmailPage() {
  return <Suspense fallback={<section className="panel narrow"><h1>Email verification</h1><p>Loading verification link…</p></section>}><VerifyEmailContent /></Suspense>;
}
