// What the API returns (see backend/main.py and PLAN_KEYS in
// backend/run_service.py). Agents fill the plan in one part at a time, and
// search results can be incomplete, so treat every part as optional.

export type RunStatus = "running" | "awaiting_review" | "approved" | "failed";

export type Requirements = {
  destination?: string;
  origin?: string;
  depart_date?: string;
  days?: number;
  budget?: number;
  travelers?: number;
  /** The country that issued it. Plans from before 2027 don't say: India. */
  passport?: string;
  food_preference?: string;
  interests?: string[];
};

export type Budget = {
  user_budget?: number;
  estimated_trip_cost?: number;
  flight_cost?: number;
  hotel_cost?: number;
  food_cost?: number;
  transport_cost?: number;
  activities_cost?: number;
  budget_reason?: string;
  optimization_suggestions?: string[];
};

export type Flight = {
  airline: string;
  departure: string;
  arrival: string;
  estimated_price: number;
  /** The price covers coming back too. Older plans only have one-way fares. */
  round_trip?: boolean;
  /** The AI's own guess, because the pages it read didn't say. */
  price_estimated?: boolean;
};

export type Hotel = {
  hotel_name: string;
  location: string;
  price_per_night: number;
  /** The AI's own guess, because the pages it read didn't say. */
  price_estimated?: boolean;
  rating: number;
  rating_estimated?: boolean;
};

export type Visa = {
  visa_required?: boolean;
  visa_type?: string;
  processing_days?: number;
  remarks?: string;
};

export type Weather = {
  /**
   * A forecast for the trip, what its dates are usually like, today's weather,
   * or an AI estimate. Plans from before 2027 don't say: it's today's.
   */
  kind?: "forecast" | "usual" | "now" | "estimate";
  /** The town it is for, and the days. */
  place?: string;
  start?: string;
  end?: string;
  /** How many past years "usual" is based on. */
  years?: number;
  temperature?: string;
  condition?: string;
  travel_advice?: string;
};

export type Day = {
  day: number;
  breakfast?: string;
  morning_activity?: string;
  lunch?: string;
  afternoon_activity?: string;
  dinner?: string;
  places?: string[];
};

export type Plan = {
  extracted_requirements?: Requirements;
  budget_report?: Budget;
  flight_options?: Flight[];
  flight_verified?: boolean;
  flight_source?: string;
  hotel_options?: Hotel[];
  hotel_verified?: boolean;
  hotel_source?: string;
  visa_report?: Visa;
  weather_report?: Weather;
  itinerary?: Day[];
  supervisor_report?: { remarks?: string[] };
  critic_report?: { critic_score?: number; weaknesses?: string[]; recommendations?: string[] };
  deals_report?: { offers?: Offer[] };
  revision_count?: number;
  /** Every change asked for, oldest first. */
  revision_history?: { comments?: string }[];
  /** Positions of the flight and hotel the owner picked for the total. */
  chosen?: Partial<Record<BookingKind, number>>;
  /** Changed by hand since the agents finished. */
  edited?: boolean;
};

/** An offer from a web page. `url` is the page it came from. */
export type Offer = {
  platform: string;
  title: string;
  coupon: string;
  description: string;
  expiry: string;
  url: string;
};

export type MapPlace = { name: string; lat: number; lon: number };

export type MapData = {
  center: MapPlace | null;
  days: { day: number; places: MapPlace[] }[];
  /** Places named in the plan that we couldn't put on the map. */
  missing: string[];
  /** False when the lookup ran out of time: ask again for the rest. */
  complete: boolean;
};

/** `joined` marks someone else's trip whose group they are in. */
export type SavedTrip = { trip_id: string; destination: string; created_at: string; joined?: boolean };

export type BookingKind = "flight" | "hotel";

/** Something the traveller booked themselves. `paid` is rupees for everyone. */
export type Booking = { name: string; paid: number };

export type Bookings = Partial<Record<BookingKind, Booking>>;

export type PackingItem = { name: string; packed: boolean };

/** Money `paid_by` paid for everyone in `split_between`, in whole rupees. A
    "payment" is one member paying another back. */
export type NewExpense = {
  kind: "expense" | "payment";
  title?: string;
  amount: number;
  paid_by: string;
  split_between: string[];
};

export type Expense = NewExpense & { id: string; title: string; added_by: string };

/** The people going on a trip, for those people only. */
export type Group = {
  /** Your own member id. */
  me: string;
  /** Whoever left is still listed if shared costs mention them. */
  members: { id: string; name: string; owner: boolean; gone: boolean }[];
  votes: { member: string; kind: BookingKind; option: number }[];
  /** Oldest first. */
  expenses: Expense[];
  /** The code in the invite link, for the trip's owner. */
  invite?: string | null;
};

/** `by` is the name the group knows them by; empty without a group. */
export type Photo = { id: string; mine: boolean; by: string };

export type Run = {
  run_id: string;
  query: string;
  status: RunStatus;
  error: string;
  revisions_left: number;
  /** The saved trip made from this plan, if it was saved. */
  saved_trip_id?: string | null;
  bookings?: Bookings;
  /** Nothing until the packing list is first changed. */
  packing?: PackingItem[] | null;
  group?: Group | null;
  photos?: Photo[] | null;
  /** Whether you asked for reminders about the trip. */
  reminders?: boolean;
  plan: Plan;
};

/** What stopped something: the person's own daily limit, everyone's, or an admin. */
export type Limit = "trips" | "changes" | "everyone" | "stopped";

export type Limits = {
  trips_left: number;
  changes_left: number;
  trips_per_day: number;
  changes_per_day: number;
  /** New trips are paused for everyone: today's free AI quota is nearly used, or
      an admin stopped planning. */
  paused: boolean;
  stopped?: boolean;
  resets_at: string;
};

export type Me = {
  signin_available: boolean;
  trips_per_day: number;
  user: { name: string; email: string } | null;
  limits: Limits | null;
  /** Whether they may open the admin page. */
  admin?: boolean;
};

/** How the site is doing (backend/admin.py). Times are seconds since 1970. */
export type Overview = {
  stopped: boolean;
  ai_limit: number;
  resets_at: string;
  /** Newest first; the first is today. */
  days: { day: string; people: number; trips: number; changes: number; ai_calls: number }[];
  /** Today's AI calls, by "provider/model". */
  models: { model: string; calls: number; failed: number; tokens: number }[];
  /** Whether the second AI provider is set up. */
  backup: boolean;
  queue: { working: number; waiting: number; at_once: number };
  /** The last 7 days. */
  plans: {
    asked: number;
    failed: number;
    typical_seconds: number | null;
    latest: { status: RunStatus; error: string; asked_at: number; waited: number | null; took: number | null }[];
  };
  problems: { source: string; message: string; level: "warning" | "error"; times: number; last_at: number }[];
  people: number;
  trips: number;
  storage: { database: number; database_limit: number; photos: number; photo_bytes: number; photo_limit: number };
};

export type AgentEvent = {
  agent: string;
  status: "started" | "completed";
  data?: Plan;
  /** When it happened, in seconds since 1970. Older plans don't say. */
  at?: number;
  /** Where the agent's data came from, once it has finished. */
  source?: string;
};
