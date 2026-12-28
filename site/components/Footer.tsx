import Link from "next/link";
import { Logo } from "@/components/Logo";

export const Footer = () => (
  <footer className="foot">
    <div className="wrap">
      <Logo />
      <p>Schliff is German for the final, precise finish on a workpiece. © 2026 Schliff Labs, Munich.</p>
      <nav><Link href="/impressum">Impressum</Link><Link href="/privacy">Privacy</Link></nav>
    </div>
  </footer>
);
