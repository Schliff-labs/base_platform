import { saveRequest, type SampleRequest } from "@/lib/db";

const LIMITS = { name: 120, email: 200, lab: 200, message: 4000 };
const fail = (status: number, detail: string) => Response.json({ detail }, { status });

function parse(body: unknown): SampleRequest | string {
  if (typeof body !== "object" || body === null) return "Please fill in the form.";
  const out = { name: "", email: "", lab: "", message: "" };
  for (const key of Object.keys(LIMITS) as (keyof typeof LIMITS)[]) {
    const value = (body as Record<string, unknown>)[key] ?? "";
    if (typeof value !== "string" || value.length > LIMITS[key]) return `Please shorten the ${key}.`;
    out[key] = value.replaceAll("\0", "").trim();
  }
  if (!out.name || !out.message) return "Please fill in your name and message.";
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(out.email)) return "Please check the email address.";
  return out;
}

export async function POST(request: Request) {
  if (Number(request.headers.get("content-length") ?? 0) > 50_000) return fail(413, "That message is too long.");
  const body = await request.json().catch(() => null);
  const parsed = parse(body);
  if (typeof parsed === "string") return fail(422, parsed);
  // People never see this field, so only bots fill it in. Let them think it worked.
  if ((body as { website?: unknown }).website) return Response.json({ ok: true }, { status: 201 });

  const { DATABASE_URL, BACKEND_URL } = process.env;
  try {
    if (DATABASE_URL) {
      if (!(await saveRequest(DATABASE_URL, parsed))) return fail(429, "Too many requests right now. Please try again later.");
      return Response.json({ ok: true }, { status: 201 });
    }
    if (BACKEND_URL) { // local development: hand it to the platform on this computer
      const res = await fetch(`${BACKEND_URL}/api/requests`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(parsed) });
      return res.ok ? Response.json({ ok: true }, { status: 201 }) : fail(res.status, "Your request could not be saved. Please try again later.");
    }
    console.error("Request lost: set DATABASE_URL");
  } catch (e) {
    console.error("Could not save a request:", (e as Error).message);
  }
  return fail(503, "Your request could not be saved. Please try again later.");
}
