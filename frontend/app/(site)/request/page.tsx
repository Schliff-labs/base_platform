import type { Metadata } from "next";
import { Suspense } from "react";
import { Gate } from "@/components/Gate";
import { RequestForm } from "@/components/RequestForm";

export const metadata: Metadata = { title: "Request a sample", description: "Tell us where your model fails. We will tell you what we can offer for that task." };

export default function RequestPage() {
  return <Gate><Suspense><RequestForm /></Suspense></Gate>;
}
