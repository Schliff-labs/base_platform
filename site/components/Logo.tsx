import Link from "next/link";

export const Logo = () => (
  <Link href="/" className="logo">
    <svg width="22" height="22" viewBox="0 0 18 18" aria-hidden>
      <path d="M9 3 16.2 12.2 13.4 15H4.6L1.8 12.2Z" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinejoin="round" />
    </svg>
    Schliff Labs
  </Link>
);
