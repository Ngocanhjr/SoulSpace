import config from "./checkout/frontend/vite.config.js";

const backend = "http://127.0.0.1:18083";
export default {
  ...config,
  server: {
    ...config.server,
    proxy: Object.fromEntries(Object.keys(config.server.proxy).map((path) => [path, backend])),
  },
};
