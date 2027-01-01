import { count } from "./format";
import type { PackingItem, Plan } from "./types";

/**
 * What to start a packing list with, worked out from the plan by rules, so it
 * costs no AI. It is only a start: people add and remove things.
 */
export function suggestPacking(plan: Plan): PackingItem[] {
  const { extracted_requirements: trip = {}, visa_report: visa, weather_report: weather, itinerary = [] } = plan;
  const words = [
    ...(trip.interests ?? []),
    ...itinerary.flatMap((day) => [day.morning_activity, day.afternoon_activity, ...(day.places ?? [])]),
  ].join(" ").toLowerCase();
  const degrees = (weather?.temperature?.match(/-?\d+(\.\d+)?/g) ?? []).map(Number);
  const low = Math.min(...degrees);
  const high = Math.max(...degrees);
  const sky = weather?.condition?.toLowerCase() ?? "";
  const abroad = visa?.visa_required;

  const names = [
    abroad ? "Passport" : "Photo ID, or passport if you’re going abroad",
    abroad && `Visa papers${visa?.visa_type ? ` (${visa.visa_type})` : ""}`,
    "Tickets and hotel bookings",
    "Cards and some cash",
    "Phone, charger and power bank",
    abroad && "Plug adapter",
    trip.days ? `Clothes for ${count(Math.min(trip.days, 7), "day")}` : "Clothes",
    "Toothbrush and toiletries",
    "Medicines and plasters",
    degrees.length > 0 && high >= 28 && "Sunscreen, sunglasses and a hat",
    degrees.length > 0 && low < 12 && "Warm jacket and layers",
    degrees.length > 0 && low < 0 && "Gloves, warm socks and a woollen cap",
    /rain|drizzle|thunder/.test(sky) && "Rain jacket or umbrella",
    /snow/.test(sky) && "Waterproof shoes",
    /\b(beach|beaches|surf\w*|swim\w*|snorkel\w*|island|lagoon)\b/.test(words) && "Swimwear and a quick-dry towel",
    /\b(trek\w*|hik\w*|trail|climb\w*|waterfalls?)\b/.test(words) && "Walking shoes with good grip",
    /\b(temples?|mosques?|monaster\w*|church\w*|shrines?|gurdwaras?)\b/.test(words) && "Clothes that cover shoulders and knees",
  ];
  return names.filter((name): name is string => !!name).map((name) => ({ name, packed: false }));
}
