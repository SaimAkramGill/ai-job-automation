"use client";

import Link from "next/link";
import { ChangeEvent, useEffect, useState } from "react";
import { useAuth } from "../providers";

const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
type Resume = {
  id: number; version_of_id: number | null; original_filename: string; title: string;
  file_size: number; review_status: string; is_primary: boolean; created_at: string;
  extracted_fields: Record<string, unknown>;
};

export default function ResumesPage() {
  const { token } = useAuth();
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [versionParent, setVersionParent] = useState("");
  const [fields, setFields] = useState<Record<string, unknown>>({});
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {};

  async function load() {
    if (!token) return;
    const response = await fetch(`${API}/api/v1/resumes`, { headers });
    if (response.ok) setResumes(await response.json());
  }
  useEffect(() => { void load(); }, [token]);

  async function upload(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file || !token) return;
    setError(""); setNotice("");
    const body = new FormData(); body.append("file", file);
    const query = versionParent ? `?version_of_id=${versionParent}` : "";
    const response = await fetch(`${API}/api/v1/resumes${query}`, { method: "POST", headers, body });
    if (!response.ok) { setError((await response.json()).detail ?? "Upload failed."); return; }
    const resume = await response.json();
    setSelected(resume.id); setFields(resume.extracted_fields); setNotice("Resume uploaded. Review the extracted information before confirming it.");
    await load();
    event.target.value = "";
  }

  async function review(confirm: boolean) {
    if (!selected || !token) return;
    const response = await fetch(`${API}/api/v1/resumes/${selected}/review`, {
      method: "PUT", headers: { ...headers, "Content-Type": "application/json" },
      body: JSON.stringify({ extracted_fields: fields, confirm }),
    });
    if (!response.ok) { setError("Could not save your review."); return; }
    setNotice(confirm ? "Confirmed facts copied to your profile." : "Draft saved for later review.");
    await load();
  }

  async function remove(id: number) {
    if (!token || !window.confirm("Delete this resume and its stored file?")) return;
    const response = await fetch(`${API}/api/v1/resumes/${id}`, { method: "DELETE", headers });
    if (response.ok) { if (selected === id) setSelected(null); await load(); }
    else setError("Could not delete the resume.");
  }

  if (!token) return <section className="panel narrow"><h1>Resumes</h1><p>Please <Link href="/login">sign in</Link> first.</p></section>;
  const active = resumes.find(item => item.id === selected);
  const updateText = (key: string, value: string) => setFields(current => ({ ...current, [key]: value }));
  return <section className="panel">
    <p className="eyebrow">CAREER PROFILE</p><h1>Resumes</h1>
    <p className="muted">Upload PDF or DOCX files up to 10 MB. JobPilot extracts a draft only; nothing enters your profile until you confirm it.</p>
    <label>Save as a new version of (optional)<select value={versionParent} onChange={e => setVersionParent(e.target.value)}><option value="">New resume</option>{resumes.map(item => <option key={item.id} value={item.id}>{item.title} (#{item.id})</option>)}</select></label>
    <label className="upload">Upload a resume<input type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document" onChange={upload} /></label>
    {error && <p className="error">{error}</p>}{notice && <p className="success">{notice}</p>}
    <div className="resume-layout">
      <aside><h2>Your resumes</h2>{resumes.map(item => <article className="resume-item" key={item.id}>
        <button className="secondary" onClick={() => { setSelected(item.id); setFields(item.extracted_fields); }}>{item.title} · {item.version_of_id ? `new version of #${item.version_of_id}` : "original"}</button>
        <p className="muted small">{item.review_status} · {(item.file_size / 1024).toFixed(0)} KB</p>
        <button className="danger small-button" onClick={() => remove(item.id)}>Delete</button>
      </article>)}{resumes.length === 0 && <p className="muted">No resumes uploaded yet.</p>}</aside>
      {active && <div><h2>Review extracted details</h2>
        <label>Full name<input value={String(fields.full_name ?? "")} onChange={e => updateText("full_name", e.target.value)} /></label>
        <label>Email<input value={String(fields.email ?? "")} onChange={e => updateText("email", e.target.value)} /></label>
        <label>Phone<input value={String(fields.phone ?? "")} onChange={e => updateText("phone", e.target.value)} /></label>
        <label>Location<input value={String(fields.location ?? "")} onChange={e => updateText("location", e.target.value)} /></label>
        <label>Professional summary<textarea rows={4} value={String(fields.summary ?? "")} onChange={e => updateText("summary", e.target.value)} /></label>
        <label>Skills (comma separated)<textarea rows={3} value={Array.isArray(fields.skills) ? fields.skills.join(", ") : ""} onChange={e => setFields(current => ({ ...current, skills: e.target.value.split(",").map(x => x.trim()).filter(Boolean) }))} /></label>
        <label>Experience entries (one per line)<textarea rows={5} value={Array.isArray(fields.experience_text) ? fields.experience_text.join("\n") : ""} onChange={e => setFields(current => ({ ...current, experience_text: e.target.value.split("\n").filter(Boolean) }))} /></label>
        <label>Education entries (one per line)<textarea rows={4} value={Array.isArray(fields.education_text) ? fields.education_text.join("\n") : ""} onChange={e => setFields(current => ({ ...current, education_text: e.target.value.split("\n").filter(Boolean) }))} /></label>
        <label>Languages (comma separated)<input value={Array.isArray(fields.languages) ? fields.languages.join(", ") : ""} onChange={e => setFields(current => ({ ...current, languages: e.target.value.split(",").map(x => x.trim()).filter(Boolean) }))} /></label>
        <label>Work authorization<input value={String(fields.work_authorization ?? "")} onChange={e => updateText("work_authorization", e.target.value)} /></label>
        <div className="actions"><button onClick={() => review(false)} className="secondary">Save draft</button><button onClick={() => review(true)}>Confirm and update profile</button></div>
        <button className="secondary" onClick={async () => { const response = await fetch(`${API}/api/v1/resumes/${active.id}/file`, { headers }); if (!response.ok) { setError("Could not download the original file."); return; } const blob = await response.blob(); const url = URL.createObjectURL(blob); const anchor = document.createElement("a"); anchor.href = url; anchor.download = active.original_filename; anchor.click(); URL.revokeObjectURL(url); }}>Download original file</button>
      </div>}
    </div>
  </section>;
}
