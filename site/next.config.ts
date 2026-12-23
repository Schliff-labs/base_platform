import type { NextConfig } from "next";
import { PHASE_PRODUCTION_BUILD } from "next/constants";
import { missingLegal } from "./lib/legal";

const config: NextConfig = {
  devIndicators: { position: "bottom-right" },
  poweredByHeader: false,
  headers() {
    return [{
      source: "/:path*",
      headers: [
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        { key: "Content-Security-Policy", value: "frame-ancestors 'none'; base-uri 'self'; form-action 'self'; object-src 'none'" },
        { key: "Strict-Transport-Security", value: "max-age=31536000" },
      ],
    }];
  },
};

export default function nextConfig(phase: string): NextConfig {
  if (phase === PHASE_PRODUCTION_BUILD && !process.env.ALLOW_DRAFT) {
    const missing = missingLegal().map((key) => `${key} in lib/legal.ts`);
    if (!process.env.NEXT_PUBLIC_SITE_URL) missing.push("NEXT_PUBLIC_SITE_URL (the public address)");
    if (missing.length) throw new Error(`Not ready to go online. Fill in: ${missing.join(", ")}. For a test build, set ALLOW_DRAFT=1.`);
  }
  return config;
}
