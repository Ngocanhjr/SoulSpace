import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { build } from '../../../frontend/node_modules/vite/dist/node/index.js';

const scripts = dirname(fileURLToPath(import.meta.url));
const frontend = resolve(scripts, '../../../frontend');
globalThis.__dirname = frontend;
const { default: config } = await import(pathToFileURL(resolve(frontend, 'vite.config.js')));
await build({
  ...config,
  root: frontend,
  configFile: false,
  build: { outDir: resolve(scripts, '../temporary/frontend-build'), emptyOutDir: false },
});
