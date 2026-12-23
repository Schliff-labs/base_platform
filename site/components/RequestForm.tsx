"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

export function RequestForm() {
  const access = useSearchParams().get("for") === "access";
  const [state, setState] = useState<"open" | "busy" | "sent">("open");
  const [error, setError] = useState("");

  async function submit(form: FormData) {
    setState("busy");
    setError("");
    try {
      const message = String(form.get("message"));
      const res = await fetch("/api/requests", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ...Object.fromEntries(form), message: access ? `[Access] ${message}` : message }),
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
      <h2>{access ? "Request access" : "Request a sample"}</h2>
      <p>{access ? "Tell us who you are and what you want to use Schliff for." : "Tell us which task your model struggles with. We will tell you what we can offer for it."}</p>
      <form method="post" onSubmit={(e) => { e.preventDefault(); void submit(new FormData(e.currentTarget)); }}>
        <label>Name<input name="name" autoComplete="name" maxLength={120} required /></label>
        <label>Email<input name="email" type="email" autoComplete="email" placeholder="you@lab.ai" maxLength={200} required /></label>
        <label>Lab or company<input name="lab" autoComplete="organization" maxLength={200} /></label>
        <label>{access ? "What do you want to use it for?" : "Which task fails, and on which robot?"}
          <textarea name="message" maxLength={3900} required placeholder={access ? undefined : "Our SO-101 drops small screws when placing them in a tray."} />
        </label>
        <label className="trap" aria-hidden="true">Leave this empty<input name="website" tabIndex={-1} autoComplete="off" /></label>
        <small>We use these details only to answer you. <Link className="link" href="/privacy">Privacy policy</Link></small>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="primary" disabled={state === "busy"}>{state === "busy" ? "Sending…" : "Send request"}</button>
      </form>
    </>
  );
}
