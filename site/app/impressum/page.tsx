import type { Metadata } from "next";
import { Detail, LegalPage } from "@/components/Legal";
import { LEGAL } from "@/lib/legal";

export const metadata: Metadata = { title: "Impressum", robots: { index: false } };

export default function Impressum() {
  return (
    <LegalPage>
      <h1>Impressum</h1>
      <h2>Angaben gemäß § 5 DDG</h2>
      <p>
        <Detail value={LEGAL.name} name="name" /><br />
        <Detail value={LEGAL.street} name="street" /><br />
        <Detail value={LEGAL.city} name="city" /><br />
        {LEGAL.country}
      </p>
      {LEGAL.representative && <p>Vertreten durch: {LEGAL.representative}</p>}
      <h2>Kontakt</h2>
      <p>E-Mail: <Detail value={LEGAL.email} name="email" />{LEGAL.phone && <><br />Telefon: {LEGAL.phone}</>}</p>
      {LEGAL.register && <><h2>Registereintrag</h2><p>{LEGAL.register}</p></>}
      {LEGAL.vatId && <><h2>Umsatzsteuer-ID</h2><p>{LEGAL.vatId}</p></>}
    </LegalPage>
  );
}
