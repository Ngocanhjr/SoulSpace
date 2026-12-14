import { registerHooks } from "node:module";

const moduleUrls = new Set(["api.js", "assets.js"].map((name) =>
  new URL(`./checkout/frontend/src/config/${name}`, import.meta.url).href,
));

registerHooks({
  load(url, context, nextLoad) {
    const loaded = nextLoad(url, context);
    if (!moduleUrls.has(url)) return loaded;
    return {
      ...loaded,
      source: "import.meta.env = { DEV: true, BASE_URL: '/' };\n" + loaded.source.toString(),
    };
  },
});
