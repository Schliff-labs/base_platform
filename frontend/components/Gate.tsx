import Link from "next/link";
import { Mark } from "@/components/Mark";

/** Two-column page with the claim on the left and a form on the right. */
export function Gate({ children }: { children: React.ReactNode }) {
  return (
    <div className="gate">
      <aside>
        <Link href="/" className="logo"><Mark size={22} /><b>Schliff</b><small>by Nebel Labs</small></Link>
        <div>
          <h1>From fog<br />to <em>signal.</em></h1>
          <p>Raw recordings in. Training-ready, robot-tested data out.</p>
        </div>
        <small>© 2026 Nebel Labs</small>
      </aside>
      <main><div>{children}</div></main>
    </div>
  );
}
