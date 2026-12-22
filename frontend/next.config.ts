import type { NextConfig } from "next";

// The browser only talks to Next.js; /api is passed on to the FastAPI backend.
const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  devIndicators: { position: "bottom-right" },
  rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
