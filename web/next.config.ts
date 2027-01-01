import type { NextConfig } from "next";

// The FastAPI backend. The browser only ever talks to this site's own /api.
// On Vercel, vercel.json sends /api to the backend before Next.js sees it.
const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

// Basic protections for every page.
const security = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

const config: NextConfig = {
  poweredByHeader: false,
  // Don't let `next dev` add an AGENTS.md to the repository.
  agentRules: false,
  experimental: { agentUpgrade: false },
  rewrites: async () =>
    process.env.VERCEL ? [] : [{ source: "/api/:path*", destination: `${backend}/api/:path*` }],
  headers: async () => [
    { source: "/:path*", headers: security },
    // So fixes to the offline copy reach people at their next visit.
    { source: "/sw.js", headers: [{ key: "Cache-Control", value: "no-cache" }] },
  ],
};

export default config;
