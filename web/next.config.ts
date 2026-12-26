import type { NextConfig } from "next";

// The FastAPI backend. The browser only ever talks to this site's own /api.
const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  poweredByHeader: false,
  // Don't let `next dev` add an AGENTS.md to the repository.
  agentRules: false,
  experimental: { agentUpgrade: false },
  rewrites: async () => [
    { source: "/api/:path*", destination: `${backend}/api/:path*` },
  ],
};

export default config;
