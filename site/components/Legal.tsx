import { Footer } from "@/components/Footer";
import { Logo } from "@/components/Logo";

/** A detail from lib/legal.ts, or a visible gap while it is missing. */
export const Detail = ({ value, name }: { value: string; name: string }) => (value ? <>{value}</> : <mark>[{name}]</mark>);

export function LegalPage({ children }: { children: React.ReactNode }) {
  return (
    <>
      <header className="topbar"><div className="wrap"><Logo /></div></header>
      <main className="wrap legal">{children}</main>
      <Footer />
    </>
  );
}
