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
};

/** How each agent in graph/workflow.py looks, wherever it appears. */
export const AGENTS = {
  memory_agent: { name: "Memory", icon: Brain, line: "var(--line-trunk)" },
  planner_agent: { name: "Planner", icon: Route, line: "var(--line-trunk)" },
  budget_agent: { name: "Budget", icon: Wallet, line: "var(--line-budget)" },
  flight_agent: { name: "Flights", icon: Plane, line: "var(--line-flight)" },
  hotel_agent: { name: "Hotels", icon: BedDouble, line: "var(--line-hotel)" },
  visa_agent: { name: "Visa", icon: Stamp, line: "var(--line-visa)" },
  weather_agent: { name: "Weather", icon: CloudSun, line: "var(--line-weather)" },
  deals_agent: { name: "Deals", icon: TicketPercent, line: "var(--line-deals)" },
  itinerary_agent: { name: "Itinerary", icon: CalendarDays, line: "var(--line-itinerary)" },
  supervisor_agent: { name: "Supervisor", icon: ClipboardCheck, line: "var(--line-trunk)" },
  critic_agent: { name: "Critic", icon: SearchCheck, line: "var(--line-trunk)" },
  revision_agent: { name: "Revision", icon: RefreshCw, line: "var(--line-trunk)" },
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
