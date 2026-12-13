const server = Bun.serve({
  port: Number(process.env.PORT ?? 3000),
  hostname: '0.0.0.0',
  routes: {
    '/api/search': () => new Response(Bun.file('./out/api/search'), {
      headers: { 'content-type': 'application/json; charset=utf-8' },
    }),
    '/*': {
      dir: './out',
      statCache: true,
    },
  },
});

console.log(`Crossgrain Docs running at ${server.url}`);
