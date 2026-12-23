import type { Metadata } from "next";
import { Suspense } from "react";
import { Gate } from "@/components/Gate";
import { RequestForm } from "@/components/RequestForm";

export const metadata: Metadata = { title: "Request a sample", description: "Tell us which task your model struggles with. We will tell you what we can offer for it." };

export default function RequestPage() {
  return <Gate><Suspense><RequestForm /></Suspense></Gate>;
}
