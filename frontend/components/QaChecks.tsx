import { human, type Check, type QA } from "@/lib/api";

/** One line per check. Modules that report no checks get a single line of their own. */
export function QaChecks({ qa }: { qa: QA[] }) {
  if (!qa.length) return <p className="muted">Not checked yet.</p>;
  const checks: Check[] = qa.flatMap((q) => (q.details.checks?.length ? q.details.checks : "skipped" in q.details ? [] : [{ name: human(q.module), score: q.score, ok: !q.flags.length }]));
  return (
    <ul className="checks">
      {checks.map((c, i) => (
        <li key={i}>{c.name}<span className={`num ${c.ok ? "lime" : "fail"}`}>{c.ok ? "Pass" : "Fail"}{c.score !== null && ` · ${c.score.toFixed(2)}`}</span></li>
      ))}
    </ul>
  );
}
