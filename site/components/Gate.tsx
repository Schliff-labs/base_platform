import Link from "next/link";
import { Logo } from "@/components/Logo";

/** Two-column page with the claim on the left and a form on the right. */
export function Gate({ children }: { children: React.ReactNode }) {
  return (
    <div className="gate">
      <aside className="dark">
        <Logo />
        <div>
          <h1>Skilled hands, turned into robot training data.</h1>
          <p>Tell us where your robot gets stuck. We reply by email.</p>
        </div>
        <small className="row"><span>© 2026 Schliff Labs</span><Link href="/impressum">Impressum</Link><Link href="/privacy">Privacy</Link></small>
      </aside>
      <main><div>{children}</div></main>
    </div>
  );
}
