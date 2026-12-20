import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  devIndicators: process.env.RETAILOPS_CAPTURE === "1" ? false : undefined,
  allowedDevOrigins: ["127.0.0.1"],
  cacheComponents: false,
  partialPrefetching: false,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    const origin = process.env.RETAILOPS_API_ORIGIN ?? "http://127.0.0.1:8000";
    return [
      { source: "/api/:path*", destination: `${origin}/api/:path*` },
      { source: "/health/:path*", destination: `${origin}/health/:path*` },
      { source: "/pipelines/:path*", destination: `${origin}/pipelines/:path*` },
    ];
  },
};

export default nextConfig;
