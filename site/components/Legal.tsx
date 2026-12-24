import Link from "next/link";
import { Footer } from "@/components/Footer";
import { Mark } from "@/components/Mark";

/** A detail from lib/legal.ts, or a visible gap while it is missing. */
export const Detail = ({ value, name }: { value: string; name: string }) => (value ? <>{value}</> : <mark>[{name}]</mark>);

export function LegalPage({ children }: { children: React.ReactNode }) {
  return (
    <>
      <header className="topbar"><div className="wrap"><Link href="/" className="logo"><Mark size={22} /><b>Schliff Labs</b></Link></div></header>
      <main className="wrap legal">{children}</main>
      <Footer />
    </>
  );
}
