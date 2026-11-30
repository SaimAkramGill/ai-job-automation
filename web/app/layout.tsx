import type { Metadata } from "next";
import Link from "next/link";
import { Providers } from "./providers";
import "./globals.css";

export const metadata: Metadata = {
  title: "JobPilot",
  description: "Open-source AI job search workspace",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <Providers>
          <header className="topbar">
            <Link href="/" className="brand">JobPilot</Link>
            <nav><Link href="/login">Sign in</Link><Link href="/register">Create account</Link><Link href="/profile">Profile</Link><Link href="/resumes">Resumes</Link><Link href="/jobs">Jobs</Link><Link href="/sources">Sources</Link></nav>
          </header>
          <main className="container">{children}</main>
          <footer className="footer">Open source · Self-hostable · Your job search stays yours</footer>
        </Providers>
      </body>
    </html>
  );
}
