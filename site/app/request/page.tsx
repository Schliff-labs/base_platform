import type { Metadata } from "next";
import { Suspense } from "react";
import { Gate } from "@/components/Gate";
import { RequestForm } from "@/components/RequestForm";

export const metadata: Metadata = { title: "Request a data check", description: "Tell us about your robot, your task and your data. The first checks are free." };

export default function RequestPage() {
  return <Gate><Suspense><RequestForm /></Suspense></Gate>;
}
