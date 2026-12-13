import path from 'node:path';
import { createMDX } from 'fumadocs-mdx/next';

const withMDX = createMDX();
const basePath = process.env.NEXT_BASE_PATH ?? '';

export default withMDX({
  output: 'export',
  trailingSlash: true,
  ...(basePath ? { basePath, assetPrefix: basePath } : {}),
  images: { unoptimized: true },
  reactStrictMode: true,
  agentRules: false,
  // Resolve the Bun workspace's hoisted dependencies from the repository root.
  turbopack: { root: path.resolve(process.cwd(), '..') },
  experimental: {
    cpus: 1,
    agentUpgrade: false,
    turbopackFileSystemCacheForBuild: true,
  },
  // Permit the proxied development preview without relaxing production settings.
  allowedDevOrigins: ['*.e2b.app'],
});
