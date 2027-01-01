/** The fields beside the request, as the form holds them: "" is left blank. */
export type Details = {
  depart_date: string;
  return_date: string;
  travelers: string;
  /** "" means India, unless the request says otherwise. */
  passport: string;
};

export const NO_DETAILS: Details = { depart_date: "", return_date: "", travelers: "", passport: "" };

// The API's own limits (state/trip_details.py).
export const MAX_DAYS = 30;
export const MAX_TRAVELLERS = 9;

const DAY = 86_400_000;

export const addDays = (iso: string, days: number) =>
  new Date(Date.parse(iso) + days * DAY).toISOString().slice(0, 10);

/** Today where the person is, as YYYY-MM-DD. */
export function today(now = new Date()) {
  const two = (n: number) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
}

/** The first thing wrong with the details, and the field to fix it in. */
export function problemWith(details: Details, now = today()): { field: keyof Details; message: string } | undefined {
  const { depart_date: leave, return_date: back, travelers } = details;
  if (leave && leave < now) return { field: "depart_date", message: "Choose a leaving date that hasn’t passed." };
  if (back && !leave) return { field: "depart_date", message: "Add the date you leave, or clear the return date." };
  if (back && back < leave) return { field: "return_date", message: "Choose a return date after the day you leave." };
  if (back && back >= addDays(leave, MAX_DAYS)) {
    return { field: "return_date", message: `We can plan trips of up to ${MAX_DAYS} days. Choose an earlier return date.` };
  }
  if (travelers && !(Number.isInteger(Number(travelers)) && +travelers >= 1 && +travelers <= MAX_TRAVELLERS)) {
    return { field: "travelers", message: `Enter a number of travellers from 1 to ${MAX_TRAVELLERS}.` };
  }
  return undefined;
}

/** What to send: only what was filled in. */
export const filledIn = ({ travelers, ...rest }: Details) => ({
  ...Object.fromEntries(Object.entries(rest).filter(([, value]) => value)),
  ...(travelers && { travelers: Number(travelers) }),
});
