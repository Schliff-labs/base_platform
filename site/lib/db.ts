import postgres from "postgres";

const MAX_PER_HOUR = 30;

export interface SampleRequest { name: string; email: string; lab: string; message: string }

let sql: ReturnType<typeof postgres> | undefined;
let ready: Promise<unknown> | undefined;

function connect(url: string) {
  sql ??= postgres(url, { max: 3, connect_timeout: 8, onnotice: () => {} });
  // The platform reads this same table (see SITE_DATABASE_URL in the README).
  ready ??= sql`
    create table if not exists samplerequest (
      id serial primary key, name text not null, email text not null, lab text not null default '',
      message text not null, created_at timestamptz not null default now()
    )`.catch((e) => { ready = undefined; throw e; });
  return ready.then(() => sql!);
}

/** Stores a request. Returns false when too many arrived in the last hour. */
export async function saveRequest(url: string, r: SampleRequest): Promise<boolean> {
  const db = await connect(url);
  await db`delete from samplerequest where created_at < now() - interval '12 months'`; // as the privacy policy says
  const rows = await db`
    insert into samplerequest (name, email, lab, message)
    select ${r.name}, ${r.email}, ${r.lab}, ${r.message}
    where (select count(*) from samplerequest where created_at > now() - interval '1 hour') < ${MAX_PER_HOUR}
    returning id`;
  return rows.length === 1;
}
