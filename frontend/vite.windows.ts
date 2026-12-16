import { mergeConfig } from "vite";
import base from "./vite.config";
import { fileURLToPath } from "node:url";

// Only Windows uses the SQLite sidecar. Normal builds keep the mobile UI.
export default mergeConfig(base, {
  resolve: {
    alias: [
      {
        find: "./Dictionary.vue",
        replacement: fileURLToPath(
          new URL("./src/WindowsDictionary.vue", import.meta.url),
        ),
      },
    ],
  },
});
