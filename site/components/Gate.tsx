import Link from "next/link";
import { Mark } from "@/components/Mark";

/** Two-column page with the claim on the left and a form on the right. */
export function Gate({ children }: { children: React.ReactNode }) {
  return (
    <div className="gate">
      <aside>
        <Link href="/" className="logo"><Mark size={22} /><b>Schliff Labs</b></Link>
        <div>
          <h1>Robot data, <em>refined.</em></h1>
          <p>Raw recordings are inspected, sorted and labelled until they are ready to train on.</p>
        </div>
        <small className="row"><span>© 2026 Schliff Labs</span><Link href="/impressum">Impressum</Link><Link href="/privacy">Privacy</Link></small>
      </aside>
      <main><div>{children}</div></main>
    </div>
  );
}
