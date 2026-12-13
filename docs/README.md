# Crossgrain documentation site

This is the Fumadocs site for Crossgrain. Application code, components, content, and source helpers live under `src/`. Reader-facing guides use the `crossgrain` command directly; Pixi appears only as an optional integration and as a repository development tool.

## Build the static site

Install the docs environment with Pixi if you are working in this repository, then run the Crossgrain task:

```sh
pixi install --locked -e docs
pixi run --locked crossgrain run docs:build
```

The build runs tests with `bun test`, generates UnoCSS, checks the TypeScript source, and builds with Turbopack. Next.js leaves the static export in `out/`; its `.next/` directory remains available for the persistent build cache.

## Development and preview

Start the Bun + Next.js development server and UnoCSS watcher:

```sh
bun run dev
```

For a production static preview, build first and then serve `out/` with Bun.serve:

```sh
bun run build
bun run preview
```

The Bun server listens on `0.0.0.0:3000`. Set `PORT` to choose another port. `bun run start` uses the same server.

The `docs:build` project task is separate from the default Python `crossgrain check` so Python contributors need not install the docs environment. Bun 1.1 or newer runs scripts, tests, UnoCSS, and the static server. Next.js's CLI runs under Node.js 22.15 or newer: the Fumadocs MDX loader uses Node's module hook API, which Bun does not currently implement. Generated `.next/`, `out/`, and `node_modules/` directories are not committed.
