import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createServer } from '../../../frontend/node_modules/vite/dist/node/index.js';

const scripts = dirname(fileURLToPath(import.meta.url));
const frontend = resolve(scripts, '../../../frontend');
const cacheDir = resolve(scripts, '../temporary/vite-cache');
const port = Number(process.argv[2]);
const backendPort = process.argv[3];

process.env.VITE_API_BASE_URL = '';
// Vite's bundled config normally supplies __dirname for the application's config.
globalThis.__dirname = frontend;
const { default: config } = await import(pathToFileURL(resolve(frontend, 'vite.config.js')));
const server = await createServer({
  ...config,
  root: frontend,
  configFile: false,
  cacheDir,
  server: {
    ...config.server,
    host: '127.0.0.1',
    port,
    strictPort: true,
    ...(backendPort && { proxy: { '/api': `http://127.0.0.1:${backendPort}` } }),
  },
});
await server.listen();
server.printUrls();
