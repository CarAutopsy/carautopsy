import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Keep the smoke build with its synthetic badge separate from deployable output.
  distDir: process.env.CARAUTOPSY_HANDBOOK_SMOKE === "1" ? ".next-handbook-smoke" : ".next",
  reactStrictMode: true,
  poweredByHeader: false,
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "X-Frame-Options", value: "DENY" },
          { key: "Referrer-Policy", value: "no-referrer" },
          { key: "Permissions-Policy", value: "geolocation=(), microphone=(), camera=(), payment=()" },
        ],
      },
    ];
  },
};

export default nextConfig;
