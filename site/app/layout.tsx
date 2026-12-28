import type { Metadata } from "next";
import { Geist } from "next/font/google";
import "./globals.css";

const sans = Geist({ variable: "--font-sans", subsets: ["latin"] });

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "http://127.0.0.1:3001"),
  title: { default: "Schliff Labs · Skilled hands, turned into robot training data", template: "%s · Schliff Labs" },
  description: "Schliff Labs turns video of people at work into data robots can learn from, with the mistakes and how they were fixed.",
  openGraph: { type: "website", siteName: "Schliff Labs" },
  twitter: { card: "summary_large_image" },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={sans.variable}>
      <body>{children}</body>
    </html>
  );
}
