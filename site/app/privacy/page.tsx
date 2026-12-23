import type { Metadata } from "next";
import { Detail, LegalPage } from "@/components/Legal";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Privacy policy", robots: { index: false } };

export default function Privacy() {
  return (
    <LegalPage>
      <h1>Privacy policy</h1>
      <h2>Who is responsible</h2>
      <p>
        <Detail value={LEGAL.name} name="name" />, <Detail value={LEGAL.street} name="street" />, <Detail value={LEGAL.city} name="city" />, {LEGAL.country}.
        Email: <Detail value={LEGAL.email} name="email" />
      </p>
      <h2>When you visit this site</h2>
      <p>Our hosting provider, <Detail value={LEGAL.host} name="host" />, processes your IP address, the time and the page you asked for, so that the site can be delivered and kept secure. The legal basis is our legitimate interest in running a secure site (Art. 6(1)(f) GDPR).</p>
      <p>We set no cookies, use no analytics, and load the fonts from our own site.</p>
      <h2>When you send a request</h2>
      <p>We store the name, email address, lab or company, message and time you sent, and use them only to answer you. The legal basis is taking steps at your request before a contract (Art. 6(1)(b) GDPR) or, otherwise, our legitimate interest in answering you (Art. 6(1)(f) GDPR). Name, email and message are required, because we can&apos;t answer without them.</p>
      <p>The data is stored with <Detail value={LEGAL.database} name="database" />. We delete it after 12 months, or earlier if you ask.</p>
      <h2>Transfer of data to the USA</h2>
      <p>This site and its database run on servers in Amsterdam, the Netherlands. They are operated for us by Railway Corporation, a company in the USA, which processes the data on our behalf. Railway runs its service largely from the USA, so your data may be transferred there or accessed from there. This applies to the technical data from your visit and to the details in your request.</p>
      <p>Railway states that it is certified under the EU-U.S. Data Privacy Framework. For certified companies, the European Commission has decided that the USA offers adequate protection (Art. 45 GDPR). Where that decision does not apply, the transfer is based on the European Commission&apos;s standard contractual clauses (Art. 46(2)(c) GDPR), which are part of <a href="https://railway.com/legal/dpa" rel="noreferrer">Railway&apos;s data processing agreement</a>.</p>
      <p>US authorities may be able to access data held by US companies. You can check Railway&apos;s certification in the <a href="https://www.dataprivacyframework.gov/list" rel="noreferrer">Data Privacy Framework list</a>, and ask us for a copy of the clauses.</p>
      <h2>Your rights</h2>
      <p>You can ask us for access to your data, and to correct, delete, restrict or transfer it. You can object to processing that is based on our legitimate interest. Write to the email address above.</p>
      <p>You can also complain to a data protection authority, for example the one where you live.</p>
    </LegalPage>
  );
}
