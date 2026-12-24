import Link from "next/link";
import { Logo } from "@/components/Logo";

/** Two-column page with the claim on the left and a form on the right. */
export function Gate({ children }: { children: React.ReactNode }) {
  return (
    <div className="gate">
      <aside>
        <Logo />
        <div>
          <h1>Train only on <em>what works.</em></h1>
          <p>Independent checks for robot demonstrations. We don&apos;t sell data.</p>
        </div>
        <small className="row"><span>© 2026 Schliff Labs</span><Link href="/impressum">Impressum</Link><Link href="/privacy">Privacy</Link></small>
      </aside>
      <main><div>{children}</div></main>
    </div>
  );
}
