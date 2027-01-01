// A made-up trip for working on the website without the real agents. Fares,
// hotels and offers are invented. Shapes match PLAN_KEYS in
// backend/run_service.py; agents match graph/workflow.py.

export const QUERY = "5 days in Bali from Delhi for 2 people, under ₹1.5 lakh. We love beaches.";

/** Always bookable, whenever this is run. */
const leaving = new Date(Date.now() + 60 * 86_400_000).toISOString().slice(0, 10);

const requirements = {
  destination: "Bali",
  origin: "Delhi",
  depart_date: leaving,
  days: 5,
  budget: 150000,
  travelers: 2,
  food_preference: "vegetarian",
  interests: ["beaches", "temples"],
};

const budget = {
  user_budget: 150000,
  estimated_trip_cost: 122600,
  flight_cost: 62000,
  hotel_cost: 25600,
  food_cost: 15000,
  transport_cost: 8000,
  activities_cost: 12000,
  budget_status: "Within Budget",
  budget_reason: "Flights use the cheapest fare found, ₹15,500 each way, for 2 travellers going and coming back. The hotel uses the cheapest one listed, ₹6,400 a night for 4 nights and 1 room. Food, local transport and activities are rough estimates.",
  optimization_suggestions: [],
};

const flights = [
  { airline: "IndiGo", departure: "05:55", arrival: "16:40", estimated_price: 15500 },
  { airline: "Air India", departure: "13:20", arrival: "00:35", estimated_price: 34500, round_trip: true },
  { airline: "Singapore Airlines", departure: "21:15", arrival: "11:50", estimated_price: 23100, price_estimated: true },
];

const hotels = [
  { hotel_name: "Sample Palm Guesthouse", location: "Seminyak", price_per_night: 6400, rating: 4.4 },
  { hotel_name: "Sample Rice Terrace Villas with Breakfast", location: "Ubud", price_per_night: 8900, price_estimated: true, rating: 4.7, rating_estimated: true },
  { hotel_name: "Sample Beach Rooms", location: "Sanur", price_per_night: 0, rating: 0 },
];

const visa = {
  visa_required: true,
  visa_type: "Visa on arrival",
  processing_days: 1,
  remarks: "Carry a passport valid for six months and a return ticket.",
};

const weather = {
  kind: "usual",
  place: "Denpasar",
  start: leaving,
  end: new Date(Date.parse(leaving) + 4 * 86_400_000).toISOString().slice(0, 10),
  years: 5,
  temperature: "24 to 30°C",
  condition: "rain on about 7 days in 10",
  travel_advice: "Pack light clothes and sunscreen. Bring a rain jacket or an umbrella.",
};

const offers = [
  {
    platform: "Sample Travel",
    title: "₹2,500 off international flights",
    coupon: "SAMPLE2500",
    description: "On bookings above ₹30,000.",
    expiry: "",
    url: "https://example.com/offers/flights",
  },
];

const itinerary = [
  {
    day: 1,
    breakfast: "Breakfast on the flight",
    morning_activity: "Land in Denpasar and check in at Seminyak",
    lunch: "Nasi campur with tempeh at a local warung",
    afternoon_activity: "Slow afternoon on Seminyak Beach",
    dinner: "Vegetable satay by the sea",
    places: ["Seminyak Beach"],
  },
  {
    day: 2,
    breakfast: "Smoothie bowls at a beach cafe",
    morning_activity: "Surf lesson for beginners",
    lunch: "Gado-gado, a peanut and vegetable salad",
    afternoon_activity: "Tanah Lot temple, then stay for sunset",
    dinner: "Indian vegetarian thali",
    places: ["Seminyak Beach", "Tanah Lot"],
  },
  {
    day: 3,
    breakfast: "Banana pancakes",
    morning_activity: "Drive to Ubud and walk the Tegallalang rice terraces",
    lunch: "Vegetarian set lunch with a view of the terraces",
    afternoon_activity: "Ubud art market and palace",
    dinner: "Jackfruit curry in Ubud",
    places: ["Tegallalang", "Ubud"],
  },
  {
    day: 4,
    breakfast: "Fruit and coffee at the hotel",
    morning_activity: "Uluwatu’s cliffs and beaches",
    lunch: "Falafel bowls near Padang Padang",
    afternoon_activity: "Uluwatu temple and the Kecak dance",
    dinner: "Grilled corn and vegetables on Jimbaran Beach",
    places: ["Uluwatu Temple", "Jimbaran Beach"],
  },
  {
    day: 5,
    breakfast: "Sunrise breakfast in Sanur",
    morning_activity: "Cycle the Sanur beach path",
    lunch: "Early lunch before leaving",
    afternoon_activity: "Shop for gifts, then fly home",
    dinner: "Dinner on the flight",
    places: ["Sanur Beach"],
  },
];

const supervisor = {
  destination: "Bali",
  budget_status: "Within Budget",
  budget_review: "PASS",
  flight_review: "PASS",
  hotel_review: "PASS",
  visa_review: "PASS",
  weather_review: "PASS",
  quality_score: 100,
  approval: true,
  remarks: [],
  corrective_actions: [],
};

const pass = (remarks) => ({ status: "PASS", remarks });

const critic = {
  budget_audit: pass("Budget looks reasonable"),
  flight_audit: pass("Flight options look valid"),
  hotel_audit: pass("Hotel options look valid"),
  visa_audit: pass("Visa information looks valid"),
  weather_audit: pass("Weather information looks valid"),
  critic_score: 86,
  critic_verdict: "APPROVED",
  passed_audits: 5,
  total_audits: 5,
  strengths: ["Well under budget", "Beaches on four of five days"],
  weaknesses: ["Day 3 has a long drive from Seminyak to Ubud"],
  recommendations: ["Spend one night in Ubud to break up the drive"],
};

const results = {
  memory_agent: {},
  planner_agent: { extracted_requirements: requirements },
  budget_agent: { budget_report: budget },
  flight_agent: {
    flight_options: flights,
    best_flight: flights[0],
    flight_verified: false,
    flight_source: "Tavily + LLM",
  },
  hotel_agent: {
    hotel_options: hotels,
    best_hotel: hotels[0],
    hotel_verified: false,
    hotel_source: "Tavily + LLM",
  },
  visa_agent: { visa_report: visa },
  weather_agent: { weather_report: weather },
  deals_agent: { deals_report: { offers } },
  itinerary_agent: { itinerary },
  supervisor_agent: {
    budget_report: budget,
    supervisor_report: supervisor,
    trip_approved: true,
    corrective_actions: [],
  },
  critic_agent: { critic_report: critic },
};

const started = (at, agent) => ({ at, event: { agent, status: "started" } });
const sources = {
  flight_agent: "Tavily + LLM",
  hotel_agent: "Tavily + LLM",
  visa_agent: "Tavily + LLM",
  weather_agent: "Open-Meteo",
  deals_agent: "Tavily + LLM",
  itinerary_agent: "LLM",
};
const completed = (at, agent, data = results[agent]) => ({
  at,
  event: { agent, status: "completed", data, source: sources[agent] },
});

/** Every event of a first plan, with when it happens in milliseconds. */
export const PLANNING = [
  started(0, "memory_agent"),
  completed(700, "memory_agent"),
  started(700, "planner_agent"),
  completed(3200, "planner_agent"),
  // The seven research agents work at the same time.
  started(3200, "budget_agent"),
  started(3200, "flight_agent"),
  started(3200, "hotel_agent"),
  started(3200, "visa_agent"),
  started(3200, "weather_agent"),
  started(3200, "deals_agent"),
  started(3200, "itinerary_agent"),
  completed(4600, "weather_agent"),
  completed(6900, "visa_agent"),
  completed(8800, "budget_agent"),
  completed(11200, "flight_agent"),
  completed(13500, "hotel_agent"),
  completed(15400, "deals_agent"),
  completed(18200, "itinerary_agent"),
  started(18200, "supervisor_agent"),
  completed(18900, "supervisor_agent"),
  started(18900, "critic_agent"),
  completed(22500, "critic_agent"),
];

/** How many of PLANNING's events have happened halfway through. */
export const HALFWAY = PLANNING.findIndex(({ event }) => event.agent === "budget_agent" && event.status === "completed") + 1;

const shorter = { ...requirements, days: 4 };
const cheaper = { ...budget, estimated_trip_cost: 111200, hotel_cost: 19200, food_cost: 12000, activities_cost: 10000,
  budget_reason: budget.budget_reason.replace("4 nights", "3 nights") };

/** "Make it 4 days": the revision agent runs the affected agents in turn. */
export const REVISION = [
  started(0, "revision_agent"),
  started(2200, "budget_agent"),
  completed(4800, "budget_agent", { budget_report: cheaper }),
  started(4800, "flight_agent"),
  completed(7600, "flight_agent"),
  started(7600, "hotel_agent"),
  completed(10200, "hotel_agent"),
  started(10200, "itinerary_agent"),
  completed(13600, "itinerary_agent", { itinerary: itinerary.slice(0, 4) }),
  completed(13700, "revision_agent", {
    extracted_requirements: shorter,
    budget_report: cheaper,
    itinerary: itinerary.slice(0, 4),
  }),
  started(13700, "supervisor_agent"),
  completed(14400, "supervisor_agent", { ...results.supervisor_agent, budget_report: cheaper }),
  started(14400, "critic_agent"),
  completed(17800, "critic_agent"),
];

/** A plan with gaps: over budget, nothing found for flights, long names. */
export const PROBLEMS = {
  extracted_requirements: {
    ...requirements,
    depart_date: "",
    passport: "United Kingdom",
    destination: "Thiruvananthapuram and Kanyakumari",
    budget: 40000,
  },
  budget_report: {
    ...budget,
    user_budget: 40000,
    estimated_trip_cost: 1248500,
    flight_cost: 1062000,
    budget_status: "Over Budget",
    optimization_suggestions: ["Travel by train instead of flying", "Stay one night fewer"],
  },
  flight_options: [],
  hotel_options: hotels,
  hotel_verified: false,
  hotel_source: "Dummy",
  weather_report: weather,
  itinerary: itinerary.slice(0, 2),
  deals_report: { offers: [] },
  critic_report: { ...critic, critic_score: 41, critic_verdict: "REJECTED", strengths: [] },
};

const at = (name, lat, lon) => ({ name, lat, lon });
const COORDINATES = {
  "Seminyak Beach": at("Seminyak Beach", -8.6913, 115.1561),
  "Tanah Lot": at("Tanah Lot", -8.6212, 115.0868),
  Tegallalang: at("Tegallalang", -8.4312, 115.2793),
  Ubud: at("Ubud", -8.5069, 115.2625),
  "Uluwatu Temple": at("Uluwatu Temple", -8.8291, 115.0849),
  "Jimbaran Beach": at("Jimbaran Beach", -8.7767, 115.1664),
  "Sanur Beach": at("Sanur Beach", -8.6936, 115.2637),
};

/** What /map answers for a plan. */
export const mapOf = (plan) => ({
  center: at("Bali", -8.65, 115.2167),
  days: (plan.itinerary ?? []).map(({ day, places }) => ({
    day,
    places: places.map((name) => COORDINATES[name]).filter(Boolean),
  })),
  missing: (plan.itinerary ?? []).flatMap(({ places }) => places.filter((name) => !COORDINATES[name])),
  complete: true,
});

/** The plan once these events have happened. */
export const planAfter = (events, plan = {}) =>
  events.reduce((all, { event }) => ({ ...all, ...event.data }), plan);
