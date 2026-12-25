import type { Metadata } from "next";
import { Suspense } from "react";
import { Gate } from "@/components/Gate";
import { RequestForm } from "@/components/RequestForm";

export const metadata: Metadata = { title: "Get in touch", description: "Tell us which tasks you need recorded, or send your own robot recordings for a check. The first checks are free." };

export default function RequestPage() {
  return <Gate><Suspense><RequestForm /></Suspense></Gate>;
}
