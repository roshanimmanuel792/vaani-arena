import type { NextConfig } from "next";
import path from "path";

const nextConfig: NextConfig = {
  // Read arena runs from the repo root one level up.
  serverExternalPackages: [],
  experimental: {
    externalDir: true,
  },
};

export default nextConfig;
