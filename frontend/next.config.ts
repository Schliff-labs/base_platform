import type { NextConfig } from "next";

// The browser only talks to Next.js; /api is passed on to the FastAPI backend.
const backend = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  devIndicators: { position: "bottom-right" },
  experimental: {
    // Videos go through this proxy. By default it cuts uploads off at 10 MB and waits 30 seconds for the backend.
    proxyClientMaxBodySize: "4gb",
    proxyTimeout: 10 * 60 * 1000,
  },
  rewrites() {
    return [{ source: "/api/:path*", destination: `${backend}/api/:path*` }];
  },
};

export default nextConfig;
