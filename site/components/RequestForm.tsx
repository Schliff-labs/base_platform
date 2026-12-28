"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

const CHECK = {
  tag: "", title: "Check my recordings", intro: "The first checks are free. Tell us what you have and we will reply by email. Please don't send any data yet.",
  company: "Company or lab", question: "Which robot and task, how much data, and in which format?", example: "SO-101, sorting screws into trays. About 2 hours, LeRobot v2.1.",
};
const FORMS: Record<string, typeof CHECK> = {
  access: { tag: "[Access] ", title: "Request access", intro: "Tell us who you are and what you want to use Schliff for.", company: "Company or lab", question: "What do you want to use it for?", example: "" },
  data: {
    tag: "[Data] ", title: "Tell us your hardest task", intro: "We are preparing our first pilot datasets with skilled people. Tell us the step your robot fails at, and we will reply by email.",
    company: "Company or lab", question: "Which task is it, and what goes wrong?",
    example: "Plugging in a cable at a workbench. The gripper misses the socket and doesn't try again.",
  },
};

export function RequestForm() {
  const form = FORMS[useSearchParams().get("for") ?? ""] ?? CHECK;
  const [state, setState] = useState<"open" | "busy" | "sent">("open");
  const [error, setError] = useState("");

  async function submit(data: FormData) {
    setState("busy");
    setError("");
    try {
      const message = String(data.get("message"));
      const res = await fetch("/api/requests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...Object.fromEntries(data), message: form.tag + message }),
      });
      if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail ?? "Your request could not be sent. Please try again later.");
      setState("sent");
    } catch (e) {
      setError((e as Error).message);
      setState("open");
    }
  }

  if (state === "sent") {
    return <><h2>Request sent</h2><p>Thank you. We will reply to the email address you gave.</p><Link className="button" href="/">Back to the start page</Link></>;
  }
  return (
    <>
      <h2>{form.title}</h2>
      <p>{form.intro}</p>
      <form method="post" onSubmit={(e) => { e.preventDefault(); void submit(new FormData(e.currentTarget)); }}>
        <label>Name<input name="name" autoComplete="name" maxLength={120} required /></label>
        <label>Email<input name="email" type="email" autoComplete="email" placeholder="you@company.com" maxLength={200} required /></label>
        <label>{form.company}<input name="lab" autoComplete="organization" maxLength={200} /></label>
        <label>{form.question}
          <textarea name="message" maxLength={3900} required placeholder={form.example} />
        </label>
        <label className="trap" aria-hidden="true">Leave this empty<input name="website" tabIndex={-1} autoComplete="off" /></label>
        <small>We use these details only to answer you. <Link href="/privacy">Privacy policy</Link></small>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={state === "busy"}>{state === "busy" ? "Sending…" : "Send request"}</button>
      </form>
    </>
  );
}
