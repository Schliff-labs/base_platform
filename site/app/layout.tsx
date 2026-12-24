import type { Metadata } from "next";
import { Instrument_Sans } from "next/font/google";
import "./globals.css";

const sans = Instrument_Sans({ variable: "--font-sans", subsets: ["latin"] });

export const metadata: Metadata = {
  metadataBase: new URL(process.env.NEXT_PUBLIC_SITE_URL ?? "http://127.0.0.1:3001"),
  title: { default: "Schliff Labs · The refinery for robot training data", template: "%s · Schliff Labs" },
  description: "Schliff Labs inspects, sorts and labels raw robot recordings and delivers datasets that are ready to train on.",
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
