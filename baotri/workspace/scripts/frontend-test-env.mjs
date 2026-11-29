import { registerHooks } from 'node:module';

// The browser build injects import.meta.env through Vite, while Node's test runner does not.
registerHooks({
  load(url, context, nextLoad) {
    const loaded = nextLoad(url, context);
    if (new URL(url).pathname.endsWith('/frontend/src/config/api.js')) {
      return { ...loaded, source: 'import.meta.env = { DEV: true };\n' + loaded.source };
    }
    return loaded;
  },
});
