import type { MetadataRoute } from "next";

/** What a phone or computer needs to install the site like an app. */
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/",
    name: "AI Travel Company",
    short_name: "AI Travel",
    description: "Your trip plans, also without internet.",
    start_url: "/",
    display: "standalone",
    background_color: "#eef2ee",
    theme_color: "#eef2ee",
    icons: [
      { src: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { src: "/icon-512.png", sizes: "512x512", type: "image/png" },
      { src: "/icon-maskable.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
