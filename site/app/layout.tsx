import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const sans = Geist({ variable: "--font-sans", subsets: ["latin"] });
const mono = Geist_Mono({ variable: "--font-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "http://127.0.0.1:3001"),
  title: { default: "Schliff Labs · Independent checks for robot training data", template: "%s · Schliff Labs" },
  description: "Schliff Labs checks robot demonstrations before you train on them: which to keep, which to drop, and why. Independent, because we don't sell data.",
  openGraph: { type: "website", siteName: "Schliff Labs" },
  twitter: { card: "summary_large_image" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${sans.variable} ${mono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
