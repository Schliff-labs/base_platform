"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { ErrorNote } from "@/components/ui";
import { api, useApi, type AuthState } from "@/lib/api";

// The public landing page is a separate app (see ../site).
const SITE = process.env.NEXT_PUBLIC_SITE_URL ?? "http://127.0.0.1:3001";

/** Only paths on this site, so a crafted link can't send people elsewhere after signing in. */
function safeNext(next: string | null): string {
  if (!next) return "/datasets";
  const url = new URL(next, location.origin);
  return url.origin === location.origin ? url.pathname + url.search : "/datasets";
}

export function SignInForm() {
  const next = useSearchParams().get("next");
  const { data } = useApi<AuthState>("/auth");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [forgot, setForgot] = useState(false);

  async function submit(form: FormData) {
    setBusy(true);
    setError("");
    try {
      await api("/auth", "POST", { email: form.get("email"), password: form.get("password") });
      location.assign(safeNext(next));
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <>
      <h2>Sign in</h2>
      <p>Welcome back. Your datasets are waiting.</p>
      {data?.email && <p className="note">You are signed in as {data.email}. <Link className="link" href="/datasets">Open the platform</Link></p>}
      {data && !data.enabled && <p className="note">Sign-in is off because no account exists yet. <Link className="link" href="/datasets">Open the platform</Link></p>}
      <form method="post" onSubmit={(e) => { e.preventDefault(); void submit(new FormData(e.currentTarget)); }}>
        <label>Email<input name="email" type="email" autoComplete="username" placeholder="you@lab.ai" required /></label>
        <label>
          <span className="between">Password<button type="button" className="link" onClick={() => setForgot(true)}>Forgot?</button></span>
          <input name="password" type="password" autoComplete="current-password" placeholder="••••••••" required />
        </label>
        {forgot && <small>Passwords are reset by hand. Ask the person who runs your Schliff platform.</small>}
        <ErrorNote>{error}</ErrorNote>
        <button className="primary" disabled={busy || data?.enabled === false}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
      <p className="after">No account yet? <a className="link" href={`${SITE}/request?for=access`}>Request access</a></p>
    </>
  );
}
