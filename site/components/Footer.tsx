import Link from "next/link";

export const Footer = () => (
  <footer className="foot">
    <div className="wrap">
      <span>© 2026 Schliff Labs · Munich</span>
      <nav><Link href="/impressum">Impressum</Link><Link href="/privacy">Privacy</Link></nav>
    </div>
  </footer>
);
