import Link from "next/link";

export const Logo = () => (
  <Link href="/" className="logo">
    <svg width="24" height="24" viewBox="0 0 18 18" aria-hidden>
      <path d="M9 3 16.2 12.2 13.4 15H4.6L1.8 12.2Z" fill="var(--lime)" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" />
    </svg>
    Schliff Labs
  </Link>
);
