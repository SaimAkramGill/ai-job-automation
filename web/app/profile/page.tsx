"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "../providers";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
type Profile = {
  full_name?: string | null; contact_email?: string | null; phone?: string | null; headline?: string | null; location?: string | null; summary?: string | null;
  skills?: string[] | null; experience?: {description?: string}[] | null; education?: {description?: string}[] | null;
  languages?: {name?: string}[] | null; work_authorization?: string | null;
};
type Me = { email: string; email_verified: boolean };

export default function ProfilePage() {
  const { token, setToken } = useAuth();
  const router = useRouter();
  const [profile, setProfile] = useState<Profile>({});
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (!token) return;
    const headers = { Authorization: `Bearer ${token}` };
    Promise.all([fetch(`${API}/api/v1/users/me`, { headers }), fetch(`${API}/api/v1/profile`, { headers })])
      .then(async ([meResponse, profileResponse]) => {
        if (meResponse.status === 401) { setToken(null); router.replace("/login"); return; }
        const me: Me = await meResponse.json();
        const p = profileResponse.status === 200 ? await profileResponse.json() : null;
        setEmail(me.email);
        if (p) setProfile(p);
      }).catch(() => setError("Could not load your profile."));
  }, [token, router, setToken]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setNotice(""); setError("");
    const response = await fetch(`${API}/api/v1/profile`, {
      method: "PUT", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify(profile),
    });
    if (!response.ok) { setError("Profile could not be saved."); return; }
    setNotice("Profile saved.");
  }

  async function exportData() {
    const response = await fetch(`${API}/api/v1/users/me/export`, { headers: { Authorization: `Bearer ${token}` } });
    if (!response.ok) { setError("Export failed."); return; }
    const blob = new Blob([JSON.stringify(await response.json(), null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob); const anchor = document.createElement("a");
    anchor.href = url; anchor.download = "jobpilot-account-export.json"; anchor.click(); URL.revokeObjectURL(url);
  }

  async function deleteAccount() {
    const password = window.prompt("Enter your password to permanently delete your account and its data:");
    if (!password) return;
    const response = await fetch(`${API}/api/v1/users/me`, {
      method: "DELETE", headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    });
    if (!response.ok) { setError("Account deletion failed. Check your password."); return; }
    setToken(null); router.replace("/");
  }

  const set = (key: keyof Profile, value: unknown) => setProfile(current => ({ ...current, [key]: value }));
  if (!token) return <section className="panel narrow"><h1>Your profile</h1><p>Please <Link href="/login">sign in</Link> to view your account.</p></section>;

  return <section className="panel"><p className="eyebrow">YOUR WORKSPACE</p><h1>Career profile</h1><p className="muted">{email}</p>
    <p className="muted">Manage the verified facts JobPilot will use for matching and resume tailoring. <Link href="/resumes">Upload or review a resume</Link>.</p>
    <form className="form" onSubmit={save}>
      <label>Full name<input value={profile.full_name ?? ""} onChange={e => set("full_name", e.target.value)} /></label>
      <label>Contact email<input type="email" value={profile.contact_email ?? ""} onChange={e => set("contact_email", e.target.value || null)} /></label>
      <label>Phone<input value={profile.phone ?? ""} onChange={e => set("phone", e.target.value)} /></label>
      <label>Professional headline<input value={profile.headline ?? ""} onChange={e => set("headline", e.target.value)} /></label>
      <label>Location<input value={profile.location ?? ""} onChange={e => set("location", e.target.value)} /></label>
      <label>Professional summary<textarea rows={5} value={profile.summary ?? ""} onChange={e => set("summary", e.target.value)} /></label>
      <label>Skills (comma separated)<textarea rows={3} value={(profile.skills ?? []).join(", ")} onChange={e => set("skills", e.target.value.split(",").map(x => x.trim()).filter(Boolean))} /></label>
      <label>Experience (one entry per line)<textarea rows={5} value={(profile.experience ?? []).map(x => x.description ?? "").join("\n")} onChange={e => set("experience", e.target.value.split("\n").filter(Boolean).map(description => ({ description })))} /></label>
      <label>Education (one entry per line)<textarea rows={4} value={(profile.education ?? []).map(x => x.description ?? "").join("\n")} onChange={e => set("education", e.target.value.split("\n").filter(Boolean).map(description => ({ description })))} /></label>
      <label>Languages (comma separated)<input value={(profile.languages ?? []).map(x => x.name ?? "").join(", ")} onChange={e => set("languages", e.target.value.split(",").map(name => name.trim()).filter(Boolean).map(name => ({ name })))} /></label>
      <label>Work authorization / visa status<input value={profile.work_authorization ?? ""} onChange={e => set("work_authorization", e.target.value)} /></label>
      {error && <p className="error">{error}</p>}{notice && <p className="success">{notice}</p>}
      <div className="actions"><button type="submit">Save profile</button><button type="button" className="secondary" onClick={exportData}>Export my data</button></div>
    </form>
    <hr /><div className="actions"><button className="secondary" onClick={() => { setToken(null); router.push("/"); }}>Sign out</button><button className="danger" onClick={deleteAccount}>Delete account</button></div>
    <p className="muted small">M1 note: sign-in state is held in memory and ends when this page is refreshed or closed. A hardened HttpOnly-cookie session is a production follow-up.</p>
  </section>;
}
