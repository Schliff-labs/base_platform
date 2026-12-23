/**
 * Who runs this site. Shown in the Impressum and the privacy policy.
 * `pnpm build` refuses to run while a required detail is empty.
 * This is a starting point, not legal advice: have both pages checked before going live.
 */
export const LEGAL = {
  name: "", // full name, or company name with its legal form
  street: "",
  city: "", // postcode and city
  country: "Germany",
  email: "", // is published, so use an address meant for the public
  // Optional: leave empty if it does not apply.
  phone: "",
  representative: "", // for a company: who represents it
  register: "", // e.g. register court and number
  vatId: "",
  // Named in the privacy policy. If you change provider or region, also rewrite its section on the USA.
  host: "Railway Corporation (USA)",
  database: "Railway Corporation (USA)",
};

const OPTIONAL = ["phone", "representative", "register", "vatId"];

export const missingLegal = () => Object.entries(LEGAL).filter(([key, value]) => !value && !OPTIONAL.includes(key)).map(([key]) => key);
