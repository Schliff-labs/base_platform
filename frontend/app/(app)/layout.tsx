import type { Metadata } from "next";
import { Sidebar } from "@/components/Sidebar";

export const metadata: Metadata = { title: "Platform", robots: { index: false } };

export default function PlatformLayout({ children }: { children: React.ReactNode }) {
  return <div className="app"><Sidebar /><main>{children}</main></div>;
}
