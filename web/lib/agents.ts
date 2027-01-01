import {
  BedDouble,
  Brain,
  CalendarDays,
  ClipboardCheck,
  CloudSun,
  Plane,
  RefreshCw,
  Route,
  SearchCheck,
  Stamp,
  TicketPercent,
  Wallet,
  type LucideIcon,
} from "lucide-react";

export type AgentLook = {
  name: string;
  icon: LucideIcon;
  /** The agent's metro line: a colour from globals.css. */
  line: string;
  /** Its job in a few words, to fit under its name on the map. */
  role: string;
  /** What it does, for someone meeting it for the first time. */
  task: string;
  /** What it works from, for agents that don't look anything up. */
  basis?: string;
};

/** How each agent in graph/workflow.py looks, wherever it appears. */
export const AGENTS = {
  memory_agent: {
    name: "Memory",
    icon: Brain,
    line: "var(--line-trunk)",
    role: "Recalls your past trips",
    task: "Looks for your own earlier trips that are like this one.",
    basis: "Trips you approved or asked to change",
  },
  planner_agent: {
    name: "Planner",
    icon: Route,
    line: "var(--line-trunk)",
    role: "Reads your request",
    task: "Reads your request, works out the details and hands out the work.",
    basis: "Your request",
  },
  budget_agent: {
    name: "Budget",
    icon: Wallet,
    line: "var(--line-budget)",
    role: "Adds up the cost",
    task: "Estimates what the whole trip will cost.",
    basis: "An AI estimate. The Supervisor swaps in the flight and hotel prices we find.",
  },
  flight_agent: {
    name: "Flights",
    icon: Plane,
    line: "var(--line-flight)",
    role: "Finds flights and fares",
    task: "Searches the web for flights and rough fares.",
  },
  hotel_agent: {
    name: "Hotels",
    icon: BedDouble,
    line: "var(--line-hotel)",
    role: "Finds places to stay",
    task: "Searches the web for hotels and prices.",
  },
  visa_agent: {
    name: "Visa",
    icon: Stamp,
    line: "var(--line-visa)",
    role: "Checks if you need one",
    task: "Checks whether Indian passport holders need a visa.",
  },
  weather_agent: {
    name: "Weather",
    icon: CloudSun,
    line: "var(--line-weather)",
    role: "Checks your travel dates",
    task: "Checks the forecast for your dates, or what they’re usually like if it’s too early for one.",
  },
  deals_agent: {
    name: "Deals",
    icon: TicketPercent,
    line: "var(--line-deals)",
    role: "Looks for travel offers",
    task: "Looks for travel offers, and drops any it can’t trace to a web page.",
  },
  itinerary_agent: {
    name: "Itinerary",
    icon: CalendarDays,
    line: "var(--line-itinerary)",
    role: "Plans each day",
    task: "Drafts each day around your interests and food preference.",
  },
  supervisor_agent: {
    name: "Supervisor",
    icon: ClipboardCheck,
    line: "var(--line-trunk)",
    role: "Checks every part",
    task: "Checks that every part arrived and the total fits your budget.",
    basis: "Fixed rules, no AI",
  },
  critic_agent: {
    name: "Critic",
    icon: SearchCheck,
    line: "var(--line-trunk)",
    role: "Scores the plan",
    task: "Reviews the whole plan against your request and scores it.",
    basis: "The finished plan, read by AI",
  },
  revision_agent: {
    name: "Revision",
    icon: RefreshCw,
    line: "var(--line-trunk)",
    role: "Handles your changes",
    task: "Works out what you want changed and runs only the agents it affects.",
    basis: "Your comments",
  },
} satisfies Record<string, AgentLook>;

export type AgentId = keyof typeof AGENTS;

/** The agents that work side by side, in the order their lines are drawn. */
export const RESEARCH = [
  "budget_agent",
  "flight_agent",
  "hotel_agent",
  "visa_agent",
  "weather_agent",
  "deals_agent",
  "itinerary_agent",
] as const satisfies readonly AgentId[];

/** What the backend calls its sources (SOURCES in backend/run_service.py). */
const SOURCES: Record<string, string> = {
  "Tavily + LLM": "Web search with Tavily, read by AI",
  LLM: "The AI’s general knowledge, not a search",
  "Open-Meteo": "Open-Meteo",
  OpenWeather: "OpenWeather",
  none: "No source answered, so treat this part as a placeholder",
};

export const sourceName = (source: string | undefined) => SOURCES[source ?? ""] ?? "Not recorded";
