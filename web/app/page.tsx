import Link from "next/link";

export default function Home() {
  return (
    <section className="hero">
      <p className="eyebrow">OPEN-SOURCE JOB SEARCH WORKSPACE</p>
      <h1>Your job search,<br />organized and focused.</h1>
      <p className="lead">Build your profile, collect opportunities, understand your matches, and manage applications in one private workspace.</p>
      <div className="actions"><Link className="button" href="/register">Create your account</Link><Link className="button secondary" href="/login">Sign in</Link></div>
      <div className="feature-grid">
        <article><h2>Your profile</h2><p>Keep career details and preferences in one place.</p></article>
        <article><h2>Your opportunities</h2><p>Build a personal job list and prepare for matching.</p></article>
        <article><h2>Your data</h2><p>Export or delete your account. Self-host the platform.</p></article>
      </div>
    </section>
  );
}
