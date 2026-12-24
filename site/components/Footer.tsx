import Link from "next/link";

export const Footer = () => (
  <footer className="foot">
    <div className="wrap">
      <span><b>Schliff</b> comes from <em>Feinschliff</em>, German for the final, precise finishing pass on a workpiece.</span>
      <nav><span>© 2026 Schliff Labs · Munich</span><Link href="/impressum">Impressum</Link><Link href="/privacy">Privacy</Link></nav>
    </div>
  </footer>
);
