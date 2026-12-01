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
          <a className="logo" href="/">PBaaS</a>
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
