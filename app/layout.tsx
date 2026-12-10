import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "PBaaS — Record once. Your AI keeps posting.",
  description:
    "Record yourself once for 2 minutes. PBaaS creates your AI avatar and voice clone, plans your weekly content, and publishes videos for your personal brand.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>
        <header className="site-header">
          <a className="logo" href="/">
            <span className="logo-mark">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="m22 8-6 4 6 4V8Z" />
                <rect x="2" y="6" width="14" height="12" rx="2" />
              </svg>
            </span>
            PBaaS
          </a>
          <nav>
            <a href="/#how">How it works</a>
            <a href="/#pricing">Pricing</a>
            <a className="nav-cta" href="/avatar">Create your avatar</a>
          </nav>
        </header>
        <main>{children}</main>
        <footer className="site-footer">
          <p>PBaaS by Noruva Labs — personal branding, produced by AI, approved by you.</p>
        </footer>
      </body>
    </html>
  );
}
